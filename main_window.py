#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Графический интерфейс для управления источником питания OWON SPE3051.
Использует драйвер owon_ps.py и PySimpleGUI.
"""
import time
import PySimpleGUI as sg

import sys
import os

# Добавляем папку субмодуля в путь поиска модулей
_DRIVER_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Owon-power-supply-driver')
if _DRIVER_DIR not in sys.path:
    sys.path.insert(0, _DRIVER_DIR)

# Теперь импортируем класс
from owon_ps import OwonPowerSupply


class OwonPSUWindow:
    """Класс главного окна управления SPE3051."""

    # Константы для обновления интерфейса
    READ_TIMEOUT_MS = 500          # Таймаут чтения событий (мс)
    MEAS_UPDATE_INTERVAL_S = 0.5   # Интервал обновления измерений (с)

    def __init__(self, port='COM7'):
        self.port = port
        self.psu = None
        self.last_meas_time = 0
        self.window = None

        # Попытка подключения к прибору
        self._connect()

    def _connect(self):
        """Подключение к источнику питания через драйвер."""
        import serial.tools.list_ports

        # 1. Проверяем, что порт вообще существует
        available = [p.device for p in serial.tools.list_ports.comports()]
        if self.port not in available:
            sg.popup_error(
                f"COM-порт {self.port} не найден.\n"
                f"Доступные порты: {available or 'нет'}"
            )
            self.psu = None
            return

        # 2. Пытаемся подключиться — позиционный аргумент, как в примере
        try:
            self.psu = OwonPowerSupply(self.port)   # <-- БЕЗ port=
        except Exception as e:
            sg.popup_error(
                f"Не удалось открыть порт {self.port}.\nОшибка: {e!r}"
            )
            self.psu = None
            return

        # 3. Небольшая пауза — прибор «просыпается» после открытия порта
        time.sleep(0.5)

        # 4. Проверка связи и перевод в remote-режим
        try:
            idn = self.psu.get_identity()
            try:
                self.psu.on_remote_mode()
            except AttributeError:
                pass  # метод опционален
            print(f"Подключено: {idn}")
        except Exception as e:
            sg.popup_error(
                f"Порт открыт, но прибор не отвечает.\nОшибка: {e!r}"
            )
            try:
                self.psu.disconnect()
            except Exception:
                pass
            self.psu = None

        idn = self.psu.get_identity()
        print(f"Подключено: {idn}")

        self.psu.on_remote_mode()
        self.psu.output_off()

        self.psu.set_voltage_limit(30.0)
        self.psu.set_current_limit(5.0)

        print("Лимиты после подключения:",
            self.psu.get_voltage_limit(),
            self.psu.get_current_limit())

    def _build_layout(self):
        """Создание layout'а окна."""
        sg.theme('Dark Amber')

        # Элементы отображения измеренных значений
        meas_volt = sg.Text('0.000 V', size=(8, 1), font=('Helvetica', 16),
                            key='-MEAS_VOLT-', text_color='yellow')
        meas_curr = sg.Text('0.000 A', size=(8, 1), font=('Helvetica', 16),
                            key='-MEAS_CURR-', text_color='cyan')
        meas_power = sg.Text('0.000 W', size=(8, 1), font=('Helvetica', 16),
                             key='-MEAS_POWER-', text_color='light green')

        # Поля ввода уставок
        input_volt = sg.InputText(key='-SET_VOLT-', size=(8, 1), default_text='0.0')
        input_curr = sg.InputText(key='-SET_CURR-', size=(8, 1), default_text='0.0')

        layout = [
            [sg.Frame('Измерения', [
                [sg.Text('Напряжение:', size=(12, 1)), meas_volt],
                [sg.Text('Ток:', size=(12, 1)), meas_curr],
                [sg.Text('Мощность:', size=(12, 1)), meas_power],
            ])],
            [sg.HorizontalSeparator()],
            [sg.Frame('Уставки', [
                [sg.Text('Напряжение, V:', size=(12, 1)), input_volt],
                [sg.Text('Ток, A:', size=(12, 1)), input_curr],
                [sg.Button('Установить', key='-SET-', size=(12, 1)),
                 sg.Button('Выход ВКЛ', key='-OUT_ON-', size=(12, 1)),
                 sg.Button('Выход ВЫКЛ', key='-OUT_OFF-', size=(12, 1))],
            ])],
            [sg.HorizontalSeparator()],
            [sg.Text('Статус:', size=(8, 1)), sg.Text('', key='-STATUS-',
                                                       text_color='yellow')],
            [sg.Button('Обновить измерения', key='-REFRESH-', size=(18, 1)),
             sg.Button('Выход', key='-EXIT-', size=(10, 1))],
        ]
        return layout

    def _update_measurements(self):
        """Запрос и обновление измеренных значений с прибора."""
        if not self.psu:
            return

        try:
            volt = self.psu.measure_voltage()
            curr = self.psu.measure_current()
            power = self.psu.get_power()
            self.window['-MEAS_VOLT-'].update(f'{volt:.3f} V')
            self.window['-MEAS_CURR-'].update(f'{curr:.3f} A')
            self.window['-MEAS_POWER-'].update(f'{power:.3f} W')
        except Exception as e:
            self._set_status(f'Ошибка измерения: {e}', 'red')

    def _set_status(self, message, color='yellow'):
        """Обновление строки статуса."""
        if self.window:
            self.window['-STATUS-'].update(message, text_color=color)

    def _handle_set(self, values):
        if not self.psu:
            self._set_status('Прибор не подключён', 'red')
            return

        try:
            voltage = float(values['-SET_VOLT-'])
            current = float(values['-SET_CURR-'])

            # Как в рабочем примере: сначала выход выкл и лимиты на максимум
            #self.psu.output_off()
            self.psu.set_voltage_limit(30.0)
            self.psu.set_current_limit(5.0)

            self.psu.set_voltage(voltage)
            self.psu.set_current(current)

            # Обратное чтение — чтобы увидеть, что реально принял прибор
            v_set = self.psu.get_voltage()
            c_set = self.psu.get_current()
            v_lim = self.psu.get_voltage_limit()
            c_lim = self.psu.get_current_limit()

            self._set_status(
                f'Задано: {v_set:.2f} В / {c_set:.2f} А '
                f'(лимиты {v_lim:.2f} В / {c_lim:.2f} А)',
                'light green'
            )
        except ValueError:
            self._set_status('Ошибка: введите числовые значения', 'red')
        except Exception as e:
            self._set_status(f'Ошибка установки: {e!r}', 'red')

    def _handle_output(self, turn_on):
        """Включение или выключение выхода."""
        if not self.psu:
            self._set_status('Прибор не подключён', 'red')
            return

        try:
            if turn_on:
                self.psu.output_on()
                self._set_status('Выход включён', 'light green')
            else:
                self.psu.output_off()
                self._set_status('Выход выключен', 'yellow')
        except Exception as e:
            self._set_status(f'Ошибка управления выходом: {e}', 'red')

    def run(self):
        """Запуск главного цикла обработки событий."""
        self.window = sg.Window('OWON SPE3051 Control', self._build_layout(),
                                finalize=True)

        # Первичное обновление измерений
        self._update_measurements()

        while True:
            event, values = self.window.read(timeout=self.READ_TIMEOUT_MS)

            # Выход
            if event in (sg.WIN_CLOSED, '-EXIT-'):
                break

            # Обработка кнопок
            if event == '-SET-':
                self._handle_set(values)
            elif event == '-OUT_ON-':
                self._handle_output(True)
            elif event == '-OUT_OFF-':
                self._handle_output(False)
            elif event == '-REFRESH-':
                self._update_measurements()

            # Периодическое обновление измерений (неблокирующее)
            now = time.time()
            if now - self.last_meas_time >= self.MEAS_UPDATE_INTERVAL_S:
                self._update_measurements()
                self.last_meas_time = now

        # Корректное закрытие
        if self.psu:
            self.psu.disconnect()
        self.window.close()