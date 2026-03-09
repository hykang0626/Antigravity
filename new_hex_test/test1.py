from jikko.jikko import *
import time
import keyboard   # 핵심!

jk = Pyjikko()
jk.serial_connect("COM3")
# jk.motor_init()

while True:
    jk.led_pwm_write(5, 200)
    time.sleep(1)
    jk.led_pwm_write(5, 100)
    time.sleep(1)
    jk.led_pwm_write(5, 10)
    time.sleep(1)