# STM32F411 Smart Home

[![Windows EXE](https://github.com/furkan-ars/STM32F411-Smart-Home/actions/workflows/windows.yml/badge.svg)](https://github.com/furkan-ars/STM32F411-Smart-Home/actions/workflows/windows.yml) · [Türkçe](#türkçe) · [Firmware](STM32F411_Firmware/Core/Src/app.c) · [Dashboard](Python_GUI/main.py)

Monitor a Black Pill board over USB CDC or explore a simulated room on a desktop. The Qt dashboard plots temperature, pressure and ambient light, displays fan PWM and shows the curtain moving toward its target. Switch between manual servo positioning and automatic light-based control.

![Dark dashboard with synthetic data](docs/dashboard.png)

## Windows x64

1. Open the latest successful [Windows EXE run](https://github.com/furkan-ars/STM32F411-Smart-Home/actions/workflows/windows.yml) while signed in to GitHub.
2. Download **SmartHome-Windows-x64** under Artifacts and extract the ZIP.
3. Run `./SmartHome.exe --demo` in PowerShell to explore synthetic telemetry. Double-click `SmartHome.exe` for the normal USB interface. Select a COM port and connect when the board is ready.

The unsigned EXE includes Python and Qt. Demo mode disables USB connection controls and uses temporary settings.

## Run from source

Use Python 3.13 in a virtual environment. From the repository root run the following commands.

```sh
cd Python_GUI
python -m pip install -r requirements.txt
python main.py --demo
```

Omit `--demo` for board operation. The interface supports Turkish and English and includes a light theme.

<details>
<summary>Light dashboard preview</summary>

![Light theme showing simulated signals](docs/light.png)
</details>

## Board and protocol

[Schematic PDF](hardware/schematic.pdf) · [PNG preview](hardware/schematic.png)

KiCad 10 ERC returned zero errors and warnings with the project settings. This does not verify physical wiring.

Open [the KiCad project](hardware/SmartHome_Final2.kicad_pro) with its adjacent schematic. Run the optional generator in a separate copy because it overwrites project files.

After installing the dashboard dependencies, launch **VirtualBoard.command** or **VirtualBoard.bat** in Python_GUI to exercise the ASCII protocol against a virtual board. The worker waits for a matching reply before sending the next request. A timeout discards pending movements.

The optional [legacy Tk dashboard](legacy/temperature_gui.py) requires Tk, matplotlib and pyserial. It is separate from the packaged Qt app.

Open the [CubeMX configuration](STM32F411_Firmware/embedded_final.ioc) to inspect the STM32F411CEU6 pin assignments. The [firmware](STM32F411_Firmware) contains the BME280 driver, ADC acquisition, USB device stack and servo logic. Verify the pinout against your board before connecting peripherals.

| Path | Responsibility |
| --- | --- |
| [USB codec](Python_GUI/communication/ascii_protocol.py) | Newline-delimited ASCII requests and replies, with request ID and status |
| [Application state](Python_GUI/core/application_state.py) | Sensor history, diagnostics and commands |
| [Simulated board](Python_GUI/simulation/mock_device.py) | Local binary packets with CRC-16 for simulated data |

A USB request such as `7 GET` ends in a newline. The response starts with the request ID, status, temperature in hundredths of a degree Celsius, raw ADC reading, target angle and automatic and stop flags. Extended responses include LED states, PWM and pressure in pascals. The dashboard accepts missing sensor values marked `NA`.

## Verification

From `Python_GUI`, run `python -m pip install pytest` and `python -m pytest -q tests`. Tests cover fragmented serial messages, invalid fields, CRC recovery, simulation, CSV export and theme switching. Windows CI also launches the packaged EXE from an empty directory, checks simulated samples, captures both themes and checks the exit status. These checks do not exercise a physical board.

## Türkçe

STM32F411 Black Pill üzerindeki sıcaklık, basınç ve ışık verilerini USB CDC üzerinden izleyebilir, fanın PWM değerini görüntüleyebilir ve perde konumunu ayarlayabilirsin. Donanım olmadan denemek için Windows paketini çıkarıp PowerShell'de `./SmartHome.exe --demo` çalıştır. Gerçek bağlantı için uygulamayı normal açıp COM portunu seç. Otomatik testler sanal verilerle çalışır.
