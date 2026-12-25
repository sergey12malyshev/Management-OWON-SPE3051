#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GUI mimicking the front panel of the OWON SPE3051 power supply.
Uses the owon_ps.py driver and PySimpleGUI.
"""
import os
import sys
import time
import serial.tools.list_ports
import PySimpleGUI as sg
import webbrowser
from version import __version__

# Add the submodule directory to the module search path
_DRIVER_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    'Owon-power-supply-driver'
)
if _DRIVER_DIR not in sys.path:
    sys.path.insert(0, _DRIVER_DIR)

from owon_ps import OwonPowerSupply

REPO_URL = 'https://github.com/sergey12malyshev/Management-OWON-SPE3051'

SPE3051_MAX_VOLTAGE_V = 30.0
SPE3051_MAX_CURRENT_A = 5.0

# Local memory presets (Memory button cycles through these)
PRESETS = [
    ('M1: 5.0V 0.5A', 5.0, 0.5),
    ('M2: 12.0V 1.0A', 12.0, 1.0),
    ('M3: 24.0V 2.0A', 24.0, 2.0),
]


def get_available_ports():
    """Return a sorted list of available COM ports."""
    return sorted(p.device for p in serial.tools.list_ports.comports())


def setup_theme():
    """Custom black/gray panel theme."""
    sg.theme_add_new('PanelDark', {
        'BACKGROUND': '#060606',
        'TEXT': '#DCDCDC',
        'INPUT': '#1E1E1E',
        'TEXT_INPUT': '#FFFFFF',
        'SCROLL': '#1E1E1E',
        'BUTTON': ('#000000', '#A8A8A8'),
        'PROGRESS': ('#FFFFFF', '#4A4A4A'),
        'BORDER': 1,
        'SLIDER_DEPTH': 0,
        'PROGRESS_DEPTH': 0,
    })
    sg.theme('PanelDark')


class OwonPSUWindow:
    """Main window class replicating the SPE3051 front panel."""

    READ_TIMEOUT_MS = 100
    MEAS_UPDATE_INTERVAL_S = 0.5

    def __init__(self, default_port=None):
        self.default_port = default_port
        self.psu = None
        self.connected = False
        self.last_meas_time = 0
        self.window = None

        # UI state
        self.target = 'V'              # V, I, OVP, OCP
        self.display_dimmed = False
        self.preset_index = 0
        self.output_start_time = None
        self.output_state = False

        # Cached values
        self.val_set_v = 0.0
        self.val_set_i = 0.0
        self.val_lim_v = SPE3051_MAX_VOLTAGE_V
        self.val_lim_i = SPE3051_MAX_CURRENT_A

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------
    def _connect(self, port):
        if not port:
            self._set_status('No COM port selected', 'red')
            return
        if self.connected:
            return

        try:
            self.psu = OwonPowerSupply(port)
            time.sleep(0.3)

            idn = self.psu.get_identity()
            print(f"Connected: {idn}")

            self.psu.on_remote_mode()
            self.psu.output_off()
            self.psu.set_voltage_limit(SPE3051_MAX_VOLTAGE_V)
            self.psu.set_current_limit(SPE3051_MAX_CURRENT_A)

            self.connected = True
            self.output_state = False
            self.output_start_time = None

            self.window['-CONNECT-'].update('Disconnect')
            self.window['-PORT-'].update(disabled=True)
            self.window['-REFRESH_PORTS-'].update(disabled=True)

            self._read_initial_state()
            self._set_controls_enabled(True)
            self._select_target('V')
            self._set_status(f'Connected: {port}', 'light green')
            self._refresh_display()
            self._update_onoff_button()

        except Exception as e:
            print(f"Connection error: {e!r}")
            sg.popup_error(f"Failed to connect to {port}.\nError: {e!r}")
            self._safe_disconnect()

    def _disconnect(self):
        if self.psu:
            try:
                self.psu.output_off()
            except Exception:
                pass
            try:
                self.psu.on_local_mode()
            except Exception:
                pass
        self._safe_disconnect()

        if self.window:
            self.window['-CONNECT-'].update('Connect')
            self.window['-PORT-'].update(disabled=False)
            self.window['-REFRESH_PORTS-'].update(disabled=False)
            self._set_status('Disconnected', 'yellow')

    def _safe_disconnect(self):
        if self.psu:
            try:
                self.psu.disconnect()
            except Exception:
                pass
        self.psu = None
        self.connected = False
        self.output_state = False
        self.output_start_time = None

        if self.window:
            self._set_controls_enabled(False)
            self._refresh_display()
            self._update_onoff_button()

    def _read_initial_state(self):
        """Read current setpoints and limits from the device."""
        try:
            self.val_set_v = self.psu.get_voltage()
            self.val_set_i = self.psu.get_current()
            self.val_lim_v = self.psu.get_voltage_limit()
            self.val_lim_i = self.psu.get_current_limit()
        except Exception as e:
            print(f"Initial state read error: {e!r}")

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_layout(self):
        setup_theme()

        ports = get_available_ports()
        if self.default_port and self.default_port in ports:
            selected_port = self.default_port
        elif ports:
            selected_port = ports[0]
        else:
            selected_port = ''

        btn_disabled_color = ('#555555', '#666666')
        panel_bg = '#1A1A1A'
        screen_bg = '#080D1A'
        sub_bg = '#122038'

        input_font = ('Consolas', 12)
        input_pad = (4, 4)

        def panel_button(text, key, size=(8, 1)):
            return sg.Button(
                text, key=key, size=size,
                font=('Segoe UI', 11, 'bold'),
                button_color=('#000000', '#A8A8A8'),
                disabled_button_color=btn_disabled_color,
                disabled=True,
                pad=(4, 4)
            )

        # --- Top display area ---
        display_frame = sg.Frame(
            '', [
                [
                    sg.Text('ON', key='-ST_ON-', size=(3, 1),
                            font=('Consolas', 11, 'bold'),
                            text_color='#1E3A1E', background_color=screen_bg,
                            justification='center'),
                    sg.Text('CV', key='-ST_MODE-', size=(3, 1),
                            font=('Consolas', 11, 'bold'),
                            text_color='#00B050', background_color=screen_bg),
                    sg.Text('T 00:00:00', key='-ST_TIME-', size=(11, 1),
                            font=('Consolas', 11), text_color='#E0E0E0',
                            background_color=screen_bg),
                    sg.Push(background_color=screen_bg),
                    sg.Text('00.00W', key='-ST_POWER-', size=(8, 1),
                            font=('Consolas', 11, 'bold'),
                            text_color='#00B0F0', background_color=screen_bg,
                            justification='right'),
                ],
                [
                    sg.Text('0.000 V', key='-MEAS_VOLT-', size=(12, 1),
                            font=('Consolas', 34, 'bold'),
                            text_color='#FFFFFF', background_color=screen_bg,
                            justification='right', expand_x=True),
                ],
                [
                    sg.Text('0.000 A', key='-MEAS_CURR-', size=(12, 1),
                            font=('Consolas', 34, 'bold'),
                            text_color='#FFFFFF', background_color=screen_bg,
                            justification='right', expand_x=True),
                ],
                [
                    sg.Column([
                        [
                            sg.Text('Set', size=(17, 1),
                                    font=('Segoe UI', 9, 'bold'),
                                    text_color='#FFFFFF',
                                    background_color=sub_bg,
                                    justification='center'),
                            sg.Text('Limit', size=(17, 1),
                                    font=('Segoe UI', 9, 'bold'),
                                    text_color='#FFFFFF',
                                    background_color=sub_bg,
                                    justification='center'),
                        ],
                        [
                            sg.Text('0.00 V 0.000 A', key='-SET_DISP-', size=(17, 1),
                                    font=('Consolas', 12, 'bold'),
                                    text_color='#FFFF00', background_color=sub_bg,
                                    justification='center'),
                            sg.Text('30.00 V 5.000 A', key='-LIM_DISP-', size=(17, 1),
                                    font=('Consolas', 12, 'bold'),
                                    text_color='#FFFF00', background_color=sub_bg,
                                    justification='center'),
                        ],
                    ], background_color=sub_bg, expand_x=True,
                        element_justification='center')
                ],
            ],
            background_color=screen_bg,
            border_width=1,
            relief=sg.RELIEF_SOLID,
            expand_x=True,
            pad=(6, 6)
        )

        # --- Left column: control buttons ---
        left_buttons_col = sg.Column(
            [
                [panel_button('V', '-BTN_V-'), panel_button('I', '-BTN_I-')],
                [panel_button('OVP', '-BTN_OVP-'), panel_button('OCP', '-BTN_OCP-')],
                [
                    panel_button('Display', '-BTN_DISPLAY-'),
                    panel_button('Memory', '-BTN_MEMORY-'),
                    sg.Button(
                        'On/Off', key='-BTN_ONOFF-', size=(9, 1),
                        font=('Segoe UI', 11, 'bold'),
                        button_color=('#000000', '#A8A8A8'),
                        disabled_button_color=btn_disabled_color,
                        disabled=True,
                        pad=(4, 4)
                    ),
                ],
            ],
            background_color=panel_bg,
            pad=(4, 4),
            vertical_alignment='top'
        )

        # --- Right column: value selection editor (fills empty area) ---
        right_editor_col = sg.Column(
            [
                [
                    sg.Text('Target:', size=(7, 1),
                            font=('Segoe UI', 10), text_color='#CCCCCC',
                            background_color=panel_bg),
                    sg.Text('V', key='-TARGET-', size=(4, 1),
                            font=('Segoe UI', 10, 'bold'), text_color='#FFFF00',
                            background_color=panel_bg),
                    sg.Text('Step:', size=(5, 1),
                            font=('Segoe UI', 10), text_color='#CCCCCC',
                            background_color=panel_bg),
                    sg.Combo(['0.01', '0.1', '1.0'], default_value='0.1',
                             key='-STEP-', size=(6, 1), readonly=True,
                             font=input_font,
                             background_color='#1E1E1E',
                             text_color='#FFFFFF',
                             pad=input_pad),
                ],
                [
                    sg.Text('Value:', size=(7, 1),
                            font=('Segoe UI', 10), text_color='#CCCCCC',
                            background_color=panel_bg),
                    sg.InputText('0.0', key='-VALUE-', size=(10, 1),
                                 font=input_font,
                                 background_color='#1E1E1E',
                                 text_color='#FFFFFF',
                                 justification='center',
                                 disabled=True,
                                 pad=input_pad),
                    sg.Button('-', key='-KNOB_DOWN-', size=(3, 1),
                              font=('Segoe UI', 10, 'bold'),
                              button_color=('#000000', '#A8A8A8'),
                              disabled_button_color=btn_disabled_color,
                              disabled=True,
                              pad=(4, 4)),
                    sg.Button('+', key='-KNOB_UP-', size=(3, 1),
                              font=('Segoe UI', 10, 'bold'),
                              button_color=('#000000', '#A8A8A8'),
                              disabled_button_color=btn_disabled_color,
                              disabled=True,
                              pad=(4, 4)),
                ],
                [
                    sg.Button('Apply', key='-APPLY-', size=(18, 1),
                              font=('Segoe UI', 11, 'bold'),
                              button_color=('#000000', '#A8A8A8'),
                              disabled_button_color=btn_disabled_color,
                              disabled=True,
                              expand_x=True,
                              pad=(4, 4)),
                ],
            ],
            background_color=panel_bg,
            pad=((14, 4), (4, 4)),
            vertical_alignment='top',
            expand_x=True
        )

        controls_row = sg.Frame(
            '', [
                [left_buttons_col, right_editor_col],
            ],
            background_color=panel_bg,
            border_width=0,
            expand_x=True,
            pad=(0, 0)
        )

        panel_frame = sg.Frame(
            '', [
                [display_frame],
                [controls_row],
            ],
            background_color=panel_bg,
            border_width=2,
            relief=sg.RELIEF_SOLID,
            expand_x=True,
            pad=(4, 4)
        )

        # --- Connection bar + status ---
        connection_frame = sg.Frame(
            '', [
                [
                    sg.Text('COM port:', size=(9, 1),
                            font=('Segoe UI', 10), text_color='#CCCCCC'),
                    sg.Combo(ports, default_value=selected_port, key='-PORT-',
                             size=(16, 1), readonly=True, font=input_font,
                             pad=input_pad),
                    sg.Button('Refresh', key='-REFRESH_PORTS-', size=(8, 1),
                              font=('Segoe UI', 10)),
                    sg.Button('Connect', key='-CONNECT-', size=(10, 1),
                              font=('Segoe UI', 10,)),
                    sg.Push(),
                    sg.Button('Exit', key='-EXIT-', size=(6, 1),
                              font=('Segoe UI', 10)),
                ],
            ],
            background_color='#111111',
            expand_x=True,
            pad=(4, 2)
        )

        layout = [
            [connection_frame],
            [panel_frame],
            [
                sg.Text('Status:', size=(7, 1), font=('Segoe UI', 9),
                        text_color='#AAAAAA'),
                sg.Text('Disconnected', key='-STATUS-', size=(28, 1),
                        font=('Segoe UI', 9), text_color='yellow'),
                sg.Push(background_color='#060606'),
                sg.Text(
                    'GitHub Repository',
                    key='-REPO_LINK-',
                    font=('Segoe UI', 9, 'underline'),
                    text_color='#4DA6FF',
                    background_color='#060606',
                    enable_events=True,
                    tooltip=REPO_URL,
                ),
            ],
        ]
        return layout

    # ------------------------------------------------------------------
    # UI helpers
    # ------------------------------------------------------------------
    def _set_controls_enabled(self, enabled):
        if not self.window:
            return
        keys = [
            '-BTN_V-', '-BTN_I-', '-BTN_OVP-', '-BTN_OCP-',
            '-BTN_DISPLAY-', '-BTN_MEMORY-',
            '-KNOB_UP-', '-KNOB_DOWN-', '-BTN_ONOFF-',
            '-VALUE-', '-APPLY-'
        ]
        for k in keys:
            try:
                self.window[k].update(disabled=not enabled)
            except Exception:
                pass

    def _update_onoff_button(self):
        """Highlight On/Off button in cyan when output is active."""
        if not self.window:
            return
        if self.connected and self.output_state:
            self.window['-BTN_ONOFF-'].update(button_color=('#000000', '#00CCFF'))
        else:
            self.window['-BTN_ONOFF-'].update(button_color=('#000000', '#A8A8A8'))

    def _set_status(self, message, color='yellow'):
        if self.window:
            self.window['-STATUS-'].update(message, text_color=color)

    def _select_target(self, target):
        self.target = target
        self.window['-TARGET-'].update(target)
        value_map = {
            'V': self.val_set_v,
            'I': self.val_set_i,
            'OVP': self.val_lim_v,
            'OCP': self.val_lim_i,
        }
        current_val = value_map.get(target, 0.0)
        self.window['-VALUE-'].update(f'{current_val:.3f}')
        default_step = '0.1' if target in ('V', 'OVP') else '0.01'
        self.window['-STEP-'].update(default_step)

    def _format_runtime(self):
        if not self.output_state or not self.output_start_time:
            return 'T 00:00:00'
        elapsed = int(time.time() - self.output_start_time)
        h = elapsed // 3600
        m = (elapsed % 3600) // 60
        s = elapsed % 60
        return f'T {h:02d}:{m:02d}:{s:02d}'

    def _parse_output_state(self, state):
        if isinstance(state, bool):
            return state
        if isinstance(state, (int, float)):
            return state != 0
        return str(state).strip().upper() in ('1', 'ON', 'TRUE')

    # ------------------------------------------------------------------
    # Device operations
    # ------------------------------------------------------------------
    def _refresh_display(self):
        """Update static display fields from cached values."""
        if not self.window:
            return

        set_text = f'{self.val_set_v:5.2f} V {self.val_set_i:6.3f} A'
        lim_text = f'{self.val_lim_v:5.2f} V {self.val_lim_i:6.3f} A'
        self.window['-SET_DISP-'].update(set_text)
        self.window['-LIM_DISP-'].update(lim_text)

        on_color = '#00FF00' if (self.output_state and not self.display_dimmed) else '#1E3A1E'
        self.window['-ST_ON-'].update(text_color=on_color)
        self.window['-ST_TIME-'].update(self._format_runtime())

    def _update_measurements(self):
        if not self.connected or not self.psu:
            return

        try:
            volt = self.psu.measure_voltage()
            curr = self.psu.measure_current()
            power = self.psu.get_power()
            out_state = self.psu.get_outputState()
            self.output_state = self._parse_output_state(out_state)

            if self.output_state and not self.output_start_time:
                self.output_start_time = time.time()
            elif not self.output_state:
                self.output_start_time = None

            mode_text = 'CV'
            mode_color = '#00B050'
            if self.val_set_i > 0 and curr >= self.val_set_i - 0.01:
                mode_text = 'CC'
                mode_color = '#FFC000'

            text_color = '#222222' if self.display_dimmed else '#FFFFFF'

            self.window['-MEAS_VOLT-'].update(
                f'{volt:.3f} V', text_color=text_color
            )
            self.window['-MEAS_CURR-'].update(
                f'{curr:.3f} A', text_color=text_color
            )
            self.window['-ST_POWER-'].update(
                f'{power:05.2f}W',
                text_color='#222222' if self.display_dimmed else '#00B0F0'
            )
            self.window['-ST_MODE-'].update(
                mode_text,
                text_color='#222222' if self.display_dimmed else mode_color
            )
            self.window['-ST_TIME-'].update(
                self._format_runtime(),
                text_color='#222222' if self.display_dimmed else '#E0E0E0'
            )
            on_color = ('#00FF00' if (self.output_state and not self.display_dimmed)
                        else '#1E3A1E')
            self.window['-ST_ON-'].update(text_color=on_color)
            self._update_onoff_button()

        except Exception as e:
            self._set_status(f'Measurement error: {e!r}', 'red')

    def _apply_value(self, value):
        """Send the selected target value to the device."""
        if not self.connected or not self.psu:
            self._set_status('Device is not connected', 'red')
            return

        try:
            if self.target == 'V':
                if not (0.0 <= value <= SPE3051_MAX_VOLTAGE_V):
                    raise ValueError(f'Voltage range 0..{SPE3051_MAX_VOLTAGE_V} V')
                self.psu.set_voltage(value)
                self.val_set_v = value

            elif self.target == 'I':
                if not (0.0 <= value <= SPE3051_MAX_CURRENT_A):
                    raise ValueError(f'Current range 0..{SPE3051_MAX_CURRENT_A} A')
                self.psu.set_current(value)
                self.val_set_i = value

            elif self.target == 'OVP':
                if not (0.0 <= value <= SPE3051_MAX_VOLTAGE_V):
                    raise ValueError(f'OVP range 0..{SPE3051_MAX_VOLTAGE_V} V')
                self.psu.set_voltage_limit(value)
                self.val_lim_v = value

            elif self.target == 'OCP':
                if not (0.0 <= value <= SPE3051_MAX_CURRENT_A):
                    raise ValueError(f'OCP range 0..{SPE3051_MAX_CURRENT_A} A')
                self.psu.set_current_limit(value)
                self.val_lim_i = value

            self.window['-VALUE-'].update(f'{value:.3f}')
            self._refresh_display()
            self._set_status(f'{self.target} set to {value:.3f}', 'light green')

        except ValueError as e:
            self._set_status(f'Input error: {e}', 'red')
        except Exception as e:
            self._set_status(f'Setpoint error: {e!r}', 'red')

    def _knob_step(self, direction):
        """Adjust the currently selected target by +1/-1 step."""
        if not self.connected:
            return
        try:
            step = float(self.window['-STEP-'].get() or '0.1')
            raw = self.window['-VALUE-'].get().replace(',', '.')
            current = float(raw)
            new_val = current + direction * step

            if self.target in ('V', 'OVP'):
                new_val = max(0.0, min(SPE3051_MAX_VOLTAGE_V, new_val))
            else:
                new_val = max(0.0, min(SPE3051_MAX_CURRENT_A, new_val))

            self._apply_value(round(new_val, 4))
        except ValueError:
            self._set_status('Invalid numeric value', 'red')
        except Exception as e:
            self._set_status(f'Step error: {e!r}', 'red')

    def _toggle_output(self):
        if not self.connected or not self.psu:
            self._set_status('Device is not connected', 'red')
            return
        try:
            new_state = not self.output_state
            if new_state:
                self.psu.output_on()
                self.output_start_time = time.time()
            else:
                self.psu.output_off()
                self.output_start_time = None
            self.output_state = new_state
            self._refresh_display()
            self._update_onoff_button()
            self._set_status('Output ON' if new_state else 'Output OFF',
                             'light green' if new_state else 'yellow')
        except Exception as e:
            self._set_status(f'Output error: {e!r}', 'red')

    def _toggle_display(self):
        self.display_dimmed = not self.display_dimmed
        self._refresh_display()
        if self.display_dimmed:
            self.window['-MEAS_VOLT-'].update(text_color='#222222')
            self.window['-MEAS_CURR-'].update(text_color='#222222')
        else:
            self.window['-MEAS_VOLT-'].update(text_color='#FFFFFF')
            self.window['-MEAS_CURR-'].update(text_color='#FFFFFF')

    def _cycle_memory(self):
        if not self.connected or not self.psu:
            self._set_status('Device is not connected', 'red')
            return
        name, v, i = PRESETS[self.preset_index]
        self.preset_index = (self.preset_index + 1) % len(PRESETS)
        try:
            self.psu.set_voltage_limit(SPE3051_MAX_VOLTAGE_V)
            self.psu.set_current_limit(SPE3051_MAX_CURRENT_A)
            self.psu.set_voltage(v)
            self.psu.set_current(i)
            self.val_set_v = v
            self.val_set_i = i
            self._refresh_display()
            self._select_target(self.target)
            self._set_status(f'Loaded {name}', 'light green')
        except Exception as e:
            self._set_status(f'Memory error: {e!r}', 'red')

    # ------------------------------------------------------------------
    # Mouse wheel for step control
    # ------------------------------------------------------------------
    def _on_mousewheel(self, event):
        try:
            if self.connected:
                if event.delta > 0:
                    self.window.write_event_value('-KNOB_UP-', None)
                elif event.delta < 0:
                    self.window.write_event_value('-KNOB_DOWN-', None)
        except Exception:
            pass

    def _on_mousewheel_linux_up(self, event):
        if self.connected:
            self.window.write_event_value('-KNOB_UP-', None)

    def _on_mousewheel_linux_down(self, event):
        if self.connected:
            self.window.write_event_value('-KNOB_DOWN-', None)

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self):
        self.window = sg.Window(
            f"OWON SPE3051 Panel v.{__version__}",
            self._build_layout(),
            finalize=True,
            resizable=True,
            element_justification='center',
            size=(660, 460),
        )

        self._refresh_display()
        self._update_onoff_button()

        try:
            self.window.TKroot.bind('<MouseWheel>', self._on_mousewheel)
            self.window.TKroot.bind('<Button-4>', self._on_mousewheel_linux_up)
            self.window.TKroot.bind('<Button-5>', self._on_mousewheel_linux_down)
        except Exception:
            pass

        while True:
            event, values = self.window.read(timeout=self.READ_TIMEOUT_MS)

            if event in (sg.WIN_CLOSED, '-EXIT-'):
                break

            if event == '-REFRESH_PORTS-':
                ports = get_available_ports()
                cur = values['-PORT-']
                if cur not in ports:
                    cur = ports[0] if ports else ''
                self.window['-PORT-'].update(values=ports, value=cur)
                self._set_status(
                    f'Ports found: {len(ports)}' if ports else 'No COM ports found',
                    'light green' if ports else 'red'
                )

            elif event == '-REPO_LINK-':
                webbrowser.open(REPO_URL)

            elif event == '-CONNECT-':
                if not self.connected:
                    self._connect(values['-PORT-'])
                else:
                    self._disconnect()

            elif event == '-BTN_V-':
                self._select_target('V')
            elif event == '-BTN_I-':
                self._select_target('I')
            elif event == '-BTN_OVP-':
                self._select_target('OVP')
            elif event == '-BTN_OCP-':
                self._select_target('OCP')

            elif event == '-BTN_DISPLAY-':
                self._toggle_display()
            elif event == '-BTN_MEMORY-':
                self._cycle_memory()
            elif event == '-BTN_ONOFF-':
                self._toggle_output()

            elif event == '-KNOB_UP-':
                self._knob_step(+1)
            elif event == '-KNOB_DOWN-':
                self._knob_step(-1)

            elif event == '-APPLY-':
                try:
                    raw = values['-VALUE-'].replace(',', '.')
                    self._apply_value(float(raw))
                except ValueError:
                    self._set_status('Invalid numeric value', 'red')

            now = time.time()
            if (self.connected and
                    now - self.last_meas_time >= self.MEAS_UPDATE_INTERVAL_S):
                self._update_measurements()
                self.last_meas_time = now

        if self.connected:
            self._disconnect()
        self.window.close()