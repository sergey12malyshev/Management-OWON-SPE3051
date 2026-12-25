#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Graphical user interface for controlling the OWON SPE3051 power supply.
Uses the owon_ps.py driver and PySimpleGUI.
"""
import os
import sys
import time
import serial.tools.list_ports
import PySimpleGUI as sg

# Add the submodule directory to the module search path
_DRIVER_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    'Owon-power-supply-driver'
)
if _DRIVER_DIR not in sys.path:
    sys.path.insert(0, _DRIVER_DIR)

# Import the driver class
from owon_ps import OwonPowerSupply


SPE3051_MAX_VOLTAGE_V = 30.0
SPE3051_MAX_CURRENT_A = 5.0


def get_available_ports():
    """Return a sorted list of available COM ports."""
    return sorted(p.device for p in serial.tools.list_ports.comports())


class OwonPSUWindow:
    """Main window class for controlling the SPE3051."""

    # UI update constants
    READ_TIMEOUT_MS = 200          # Event read timeout (ms)
    MEAS_UPDATE_INTERVAL_S = 0.5   # Measurement refresh interval (s)

    def __init__(self, default_port=None):
        self.default_port = default_port
        self.psu = None
        self.connected = False
        self.last_meas_time = 0
        self.window = None

    # ------------------------------------------------------------------
    # Connection management
    # ------------------------------------------------------------------
    def _connect(self, port):
        """Connect to the selected COM port and initialize the device."""
        if not port:
            self._set_status('No COM port selected', 'red')
            return

        if self.connected:
            return

        try:
            self.psu = OwonPowerSupply(port)  # Positional argument, as in the example
            time.sleep(0.3)

            idn = self.psu.get_identity()
            print(f"Connected: {idn}")

            # Initialization sequence matching the working example
            self.psu.on_remote_mode()
            self.psu.output_off()
            self.psu.set_voltage_limit(SPE3051_MAX_VOLTAGE_V)
            self.psu.set_current_limit(SPE3051_MAX_CURRENT_A)

            print(
                "Limits after connection:",
                self.psu.get_voltage_limit(),
                self.psu.get_current_limit()
            )

            self.connected = True
            self.window['-CONNECT-'].update('Disconnect')
            self.window['-PORT-'].update(disabled=True)
            self.window['-REFRESH_PORTS-'].update(disabled=True)
            self._set_controls_enabled(True)
            self._set_status(f'Connected to {port}', 'light green')
            self._update_measurements()

        except Exception as e:
            print(f"Connection error: {e!r}")
            sg.popup_error(
                f"Failed to connect to {port}.\n"
                f"Error: {e!r}"
            )
            self._safe_disconnect()

    def _disconnect(self):
        """Safely disconnect and return the device to local mode."""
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
        """Close the serial port without raising exceptions."""
        if self.psu:
            try:
                self.psu.disconnect()
            except Exception:
                pass
        self.psu = None
        self.connected = False

        if self.window:
            self._set_controls_enabled(False)
            self.window['-MEAS_VOLT-'].update('0.000 V')
            self.window['-MEAS_CURR-'].update('0.000 A')
            self.window['-MEAS_POWER-'].update('0.000 W')

    # ------------------------------------------------------------------
    # UI construction and helpers
    # ------------------------------------------------------------------
    def setup_theme(self):
        """Custom black-and-gray theme."""
        sg.theme_add_new('BlackGray', {
            'BACKGROUND': '#000000',        # window / frame background
            'TEXT': '#DCDCDC',              # labels
            'INPUT': '#2B2B2B',             # input field background
            'TEXT_INPUT': '#FFFFFF',        # text inside inputs
            'SCROLL': '#2B2B2B',
            'BUTTON': ('#FFFFFF', '#4A4A4A'),   # (text, background) — gray buttons
            'PROGRESS': ('#FFFFFF', '#4A4A4A'),
            'BORDER': 1,
            'SLIDER_DEPTH': 0,
            'PROGRESS_DEPTH': 0,
        })
        sg.theme('BlackGray')

    def _build_layout(self):
        """Build the main window layout."""
        self.setup_theme()

        ports = get_available_ports()
        if self.default_port and self.default_port in ports:
            selected_port = self.default_port
        elif ports:
            selected_port = ports[0]
        else:
            selected_port = ''

        # Measurement display fields
        meas_volt = sg.Text(
            '0.000 V', size=(9, 1), font=('Helvetica', 16),
            key='-MEAS_VOLT-', text_color='yellow'
        )
        meas_curr = sg.Text(
            '0.000 A', size=(9, 1), font=('Helvetica', 16),
            key='-MEAS_CURR-', text_color='cyan'
        )
        meas_power = sg.Text(
            '0.000 W', size=(9, 1), font=('Helvetica', 16),
            key='-MEAS_POWER-', text_color='light green'
        )

        # Setpoint input fields
        input_volt = sg.InputText(
            key='-SET_VOLT-', size=(8, 1),
            default_text='0.0', disabled=True
        )
        input_curr = sg.InputText(
            key='-SET_CURR-', size=(8, 1),
            default_text='0.0', disabled=True
        )

        layout = [
            [sg.Frame('Connection', [
                [
                    sg.Text('COM port:', size=(10, 1)),
                    sg.Combo(
                        ports,
                        default_value=selected_port,
                        key='-PORT-',
                        size=(18, 1),
                        readonly=True
                    ),
                    sg.Button('Refresh', key='-REFRESH_PORTS-', size=(8, 1)),
                    sg.Button('Connect', key='-CONNECT-', size=(8, 1)),
                ],
            ], expand_x=True)],
            [sg.HorizontalSeparator()],
            [sg.Frame('Measurements', [
                [sg.Text('Voltage:', size=(12, 1)), meas_volt],
                [sg.Text('Current:', size=(12, 1)), meas_curr],
                [sg.Text('Power:', size=(12, 1)), meas_power],
            ], expand_x=True)],
            [sg.HorizontalSeparator()],
            [sg.Frame('Setpoints', [
                [sg.Text('Voltage, V:', size=(12, 1)), input_volt],
                [sg.Text('Current, A:', size=(12, 1)), input_curr],
                [
                    sg.Button('Apply', key='-SET-', size=(12, 1), disabled=True),
                    sg.Button('Output ON', key='-OUT_ON-', size=(12, 1), disabled=True),
                    sg.Button('Output OFF', key='-OUT_OFF-', size=(12, 1), disabled=True),
                ],
            ], expand_x=True)],
            [sg.HorizontalSeparator()],
            [
                sg.Text('Status:', size=(8, 1)),
                sg.Text('Disconnected', key='-STATUS-', text_color='yellow', size=(55, 1)),
            ],
            [
                sg.Button('Refresh', key='-REFRESH-', size=(14, 1), disabled=True),
                sg.Button('Exit', key='-EXIT-', size=(10, 1)),
            ],
        ]
        return layout

    def _set_controls_enabled(self, enabled):
        """Enable or disable device-control widgets."""
        if not self.window:
            return

        for key in ('-SET_VOLT-', '-SET_CURR-', '-SET-',
                    '-OUT_ON-', '-OUT_OFF-', '-REFRESH-'):
            try:
                self.window[key].update(disabled=not enabled)
            except Exception:
                pass

    def _set_status(self, message, color='yellow'):
        """Update the status line."""
        if self.window:
            self.window['-STATUS-'].update(message, text_color=color)

    # ------------------------------------------------------------------
    # Device operations
    # ------------------------------------------------------------------
    def _update_measurements(self):
        """Read and display measured values from the device."""
        if not self.connected or not self.psu:
            return

        try:
            volt = self.psu.measure_voltage()
            curr = self.psu.measure_current()
            power = self.psu.get_power()
            self.window['-MEAS_VOLT-'].update(f'{volt:.3f} V')
            self.window['-MEAS_CURR-'].update(f'{curr:.3f} A')
            self.window['-MEAS_POWER-'].update(f'{power:.3f} W')
        except Exception as e:
            self._set_status(f'Measurement error: {e!r}', 'red')

    def _handle_set(self, values):
        """Apply voltage and current setpoints."""
        if not self.connected or not self.psu:
            self._set_status('Device is not connected', 'red')
            return

        try:
            voltage = float(values['-SET_VOLT-'])
            current = float(values['-SET_CURR-'])

            if not (0.0 <= voltage <= SPE3051_MAX_VOLTAGE_V):
                raise ValueError(f'Voltage must be within 0..{SPE3051_MAX_VOLTAGE_V} V')
            if not (0.0 <= current <= SPE3051_MAX_CURRENT_A):
                raise ValueError(f'Current must be within 0..{SPE3051_MAX_CURRENT_A} A')

            # Match the working example: keep maximum limits before applying setpoints
            # self.psu.output_off()
            self.psu.set_voltage_limit(SPE3051_MAX_VOLTAGE_V)
            self.psu.set_current_limit(SPE3051_MAX_CURRENT_A)

            self.psu.set_voltage(voltage)
            self.psu.set_current(current)

            # Read back to verify what the device actually accepted
            v_set = self.psu.get_voltage()
            c_set = self.psu.get_current()
            v_lim = self.psu.get_voltage_limit()
            c_lim = self.psu.get_current_limit()

            self._set_status(
                f'Set: {v_set:.2f} V / {c_set:.2f} A '
                f'(limits {v_lim:.2f} V / {c_lim:.2f} A)',
                'light green'
            )
        except ValueError as e:
            self._set_status(f'Input error: {e}', 'red')
        except Exception as e:
            self._set_status(f'Setpoint error: {e!r}', 'red')

    def _handle_output(self, turn_on):
        """Turn the output on or off."""
        if not self.connected or not self.psu:
            self._set_status('Device is not connected', 'red')
            return

        try:
            if turn_on:
                self.psu.output_on()
                self._set_status('Output ON', 'light green')
            else:
                self.psu.output_off()
                self._set_status('Output OFF', 'yellow')
        except Exception as e:
            self._set_status(f'Output control error: {e!r}', 'red')

    # ------------------------------------------------------------------
    # Main event loop
    # ------------------------------------------------------------------
    def run(self):
        """Start the main event loop."""
        self.window = sg.Window(
        'OWON SPE3051 Control',
        self._build_layout(),
        size=(450, 400),
        finalize=True,
        resizable=True,
        element_justification='left',
        )

        while True:
            event, values = self.window.read(timeout=self.READ_TIMEOUT_MS)

            if event in (sg.WIN_CLOSED, '-EXIT-'):
                break

            if event == '-REFRESH_PORTS-':
                ports = get_available_ports()
                current = values['-PORT-']
                if current not in ports:
                    current = ports[0] if ports else ''
                self.window['-PORT-'].update(values=ports, value=current)
                self._set_status(
                    f'Ports found: {len(ports)}' if ports else 'No COM ports found',
                    'light green' if ports else 'red'
                )

            elif event == '-CONNECT-':
                if not self.connected:
                    self._connect(values['-PORT-'])
                else:
                    self._disconnect()

            elif event == '-SET-':
                self._handle_set(values)

            elif event == '-OUT_ON-':
                self._handle_output(True)

            elif event == '-OUT_OFF-':
                self._handle_output(False)

            elif event == '-REFRESH-':
                self._update_measurements()

            # Periodic measurement refresh
            now = time.time()
            if (self.connected and
                    now - self.last_meas_time >= self.MEAS_UPDATE_INTERVAL_S):
                self._update_measurements()
                self.last_meas_time = now

        # Clean shutdown
        if self.connected:
            self._disconnect()
        self.window.close()