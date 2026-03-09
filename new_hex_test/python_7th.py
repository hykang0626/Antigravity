#스마트 가로등
#빛의 합성, 이중조건문, 조도센서, 네오픽셀
from jikko.jikko import *
jk = Pyjikko()
PORT = 'COM3'
NEO = 7
CDS = A0
jk.serial_connect(PORT)
# jk.start()
jk.lcd_set(0x27, 16, 2)
jk.neopixel_set(NEO, 4)
'''
jk.neopixel_bright(NEO, 20)
jk.neopixel_display_all(NEO, 0, 0, 255)
time.sleep(1)
jk.neopixel_clear(NEO)
while True:
    jk.neopixel_display(NEO,0,255,0,0)
    time.sleep(1)
    jk.neopixel_display(NEO, 1, 255, 255,0)
    time.sleep(1)
    jk.neopixel_clear(NEO)
    '''
while True:
    light = jk.cds_read(CDS)
    # print("light =", light, type(light))
    jk.lcd_display(0, 0, str(light))
    if light < 200:
        jk.neopixel_clear(NEO)
        time.sleep(1)
    elif 200 <= light < 300:
        jk.neopixel_display(NEO, 0, 255, 255, 255)
        jk.neopixel_display(NEO, 1, 255, 255, 255)
        time.sleep(1)
    else:
        jk.neopixel_display_all(NEO, 0, 255, 0)
        time.sleep(1)
    jk.neopixel_clear(NEO)