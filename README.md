# Management-OWON-SPE3051

A GUI for controlling the **OWON SPE3051** (30 V / 5 A) laboratory power supply via USB (virtual COM port).

<img src="image/screen.bmp" width="500">

## Features

- Output control: on/off, voltage, current
- OVP (Over-Voltage Protection) / OCP (Over-Current Protection) settings
- Real-time measurements (V, A, W)
- Value presets and a dark theme
- USB connection (virtual COM port)

## Requirements

- Python 3.6+
- `PySimpleGUI`, `pyserial`
- [`owon_ps.py`](https://github.com/sergey12malyshev/Owon-power-supply-driver) driver (submodule)

## Installation and Usage

```bash
git clone --recursive https://github.com/sergey12malyshev/Management-OWON-SPE3051.git
cd Management-OWON-SPE3051
pip install PySimpleGUI pyserial
python main.py
```
Select the COM port in the window → click "Connect" → adjust voltage/current.

## Building an .exe File

Run `createExecutableFile.cmd`.
The resulting file will be located at `dist\Management-OWON-SPE3051.exe`.

## Links
Driver repository: sergey12malyshev/Owon-power-supply-driver

Programming manual (SCPI) for the SP/SPE series: `SP_and_SPE_series_programming_manual.pdf`

PySimpleGUI documentation: https://docs.pysimplegui.com