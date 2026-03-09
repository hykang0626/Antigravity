#전자오르골
#빛과 소리, LED와 부저
#led
from jikko.jikko import *
jk = Pyjikko()
PORT = 'COM3'

jk.serial_connect(PORT)
# jk.start()

# jk.led_digital(5, HIGH)
jk.led_digital(5, 1)

# num = 0

# while num<3:
#     jk.led_digital(5, 1)
#     time.sleep(1)
#     jk.led_digital(5, 0)
#     time.sleep(1)
#     num += 1
   
#     #부저
# BUZZER = 6
# while True:
#     jk.buzzer(BUZZER, 131, 1)
#     time.sleep(1)

while True:
    jk.led_pwm_write(5, 200)
    time.sleep(1)
    jk.led_pwm_write(5, 100)
    time.sleep(1)
    jk.led_pwm_write(5, 10)
    time.sleep(1)