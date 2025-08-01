import time
import board
import busio
import subprocess
import signal
from adafruit_ads1x15.analog_in import AnalogIn
import adafruit_ads1x15.ads1115 as ADS
from adafruit_bme280.advanced import Adafruit_BME280_I2C
import adafruit_sgp40

while True:
    # Initialize I2C bus
    i2c = busio.I2C(board.SCL, board.SDA)

    # ---------------- BME280: Temperature / Humidity / Pressure ----------------
    try:
        bme280 = Adafruit_BME280_I2C(i2c, address=0x77)
        print(f"[BME280] Temp: {bme280.temperature:.2f}°C, Humidity: {bme280.humidity:.2f}%, Pressure: {bme280.pressure:.2f} hPa")
    except Exception as e:
        print(f"[BME280] Not available: {e}")
    text1 = f"Temp: {bme280.temperature:.2f}°C, Humidity: {bme280.humidity:.2f}%, Pressure: {bme280.pressure:.2f} hPa; "

    # ---------------- SGP40: VOC Index from AQ11 ----------------
    import sys
    from time import sleep
    from ens160 import Driver, OpModes
    from ens160.i2c import SMBusRetryingI2C

    dev = Driver(SMBusRetryingI2C(0x52, 1))
    dev.init()
    part_id = dev.get_part_id()
    dev.set_rh_compensation(55.0)
    dev.set_temp_compensation_fahrenheit(72.5)
    dev.set_operating_mode(OpModes.STANDARD)

    count = 0
    while count <= 8:
        status = dev.get_device_status()
        if status.new_data:
            count += 1
            AQI = dev.get_aqi()
            eCO2 = dev.get_eco2()
            TVOC = dev.get_tvoc()
        else:
            sleep(0.1)

    print(f"AQI={AQI}, eCO2={eCO2}ppm, TVOC={TVOC}ppb")

    AQ_dict = {
        1: ["Good", "0,255,0"],
        2: ["Moderate", "144,238,144"],
        3: ["Poor", "255,255,0"],
        4: ["Very poor", "255,165,0"],
        5: ["Severe", "255,0,0"]
    }
    text2 = f"AQI={AQ_dict[AQI][0]}, eCO2={eCO2}ppm, TVOC={TVOC}ppb; "
    aq_color = AQ_dict[AQI][1]

    # ---------------- MICS6814 via ADS1115: AQ5 Click ----------------
    import os
    import ADS1x15

    ADS = ADS1x15.ADS1115(1, 0x48)
    print(os.path.basename(__file__))
    print("ADS1X15_LIB_VERSION: {}".format(ADS1x15.__version__))

    ADS.setGain(ADS.PGA_4_096V)

    def scale(value, in_min, in_max, out_min, out_max):
        value = max(in_min, min(value, in_max))
        return ((value - in_min) * (out_max - out_min) / (in_max - in_min)) + out_min

    red_v = ADS.toVoltage(ADS.readADC(0))
    nh3_v = ADS.toVoltage(ADS.readADC(1))
    ox_v = ADS.toVoltage(ADS.readADC(2))

    co_ppm = scale(red_v, 1.0, 2.8, 0, 10)
    ch4_ppm = scale(red_v, 1.0, 2.8, 0, 20)
    c3h8_ppm = scale(red_v, 1.0, 2.8, 0, 15)
    c4h10_ppm = scale(red_v, 1.0, 2.8, 0, 15)
    nh3_ppm = scale(nh3_v, 1.0, 2.5, 0, 30)
    no2_ppm = scale(ox_v, 0.0, 2.6, 0, 0.02) * 1000
    ethanol_ppm = scale(ox_v, 1.0, 2.6, 0, 5)
    h2_ppm = scale(ox_v, 1.0, 2.6, 0, 10)

    print("======== Approximated Gas Concentrations (ppm) ========")
    print(f"CO       (RED):  {co_ppm:.2f} ppm")
    print(f"CH₄      (RED):  {ch4_ppm:.2f} ppm")
    print(f"C₃H₈     (RED):  {c3h8_ppm:.2f} ppm")
    print(f"C₄H₁₀    (RED):  {c4h10_ppm:.2f} ppm")
    print(f"NH₃      (NH3):  {nh3_ppm:.2f} ppm")
    print(f"NO₂      (OX):   {no2_ppm:.2f} ppb")
    print(f"Ethanol  (OX):   {ethanol_ppm:.2f} ppm")
    print(f"H₂       (OX):   {h2_ppm:.2f} ppm")
    print("=======================================================\n")

    text3 = f"CO: {co_ppm:.2f} ppm; CH4: {ch4_ppm:.2f} ppm; C3H8: {c3h8_ppm:.2f} ppm; C4H10: {c4h10_ppm:.2f} ppm; NH3: {nh3_ppm:.2f} ppm; NO2: {no2_ppm:.2f} ppb; Ethanol: {ethanol_ppm:.2f} ppm; H2: {h2_ppm:.2f} ppm; "

    SCROLL_CMD = "./scrolling-text-example"
    LED_ARGS = [
        "--led-cols=64", "--led-rows=32", "--led-chain=4",
        "--led-slowdown-gpio=4", "--led-no-hardware-pulse",
        "-f", "../fonts/10x20.bdf", "-y", "5"
    ]

    def scroll_text(text, color, bg, duration):
        full_cmd = [SCROLL_CMD] + LED_ARGS + ["-C", color, "-B", bg, text]
        try:
            proc = subprocess.Popen(full_cmd)
            time.sleep(duration)
            proc.terminate()
            proc.wait()
            print(f"Scrolling for {duration}s done.")
        except FileNotFoundError:
            print("\n[ERROR] 'scrolling-text-example' not found.")
            print("Make sure it's compiled in the same folder.")
            print("Run this in the terminal:\n")
            print("  cd ~/Desktop/rpi-rgb-led-matrix/examples-api-use")
            print("  make scrolling-text-example\n")

    scroll_text(text1, "0,255,255", "0,0,0", 12)
    scroll_text(text2, aq_color, "0,0,0", 9)
    scroll_text(text3, "255,0,255", "0,0,0", 23)
