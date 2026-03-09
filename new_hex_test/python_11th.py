#스마트팜
from jikko.jikko import *
jk= Pyjikko()


PORT = 'COM3'
SOIL = A1
SERVO = 8
CDS = A0
NEO = 7
TEM_HUM = 4

jk.serial_connect(PORT)
# jk.start()

jk.lcd_set(0x27, 16, 2)
jk.neopixel_set(NEO, 4)
jk.neopixel_bright(NEO, 20)

while True:
    temp  = jk.temp_read(TEM_HUM)
    humi = jk.humi_read(TEM_HUM)
    water = jk.soil_read(SOIL)
    light = jk.cds_read(CDS)
    
    jk.lcd_display(0, 0, str(temp))
    jk.lcd_display(0, 1, str(humi))
    jk.lcd_display(8, 0, str(water))
    jk.lcd_display(8, 1, str(light))
    
    if light > 300:
        print("neopixel_on")
        jk.neopixel_display_all(NEO,255, 255, 0)
    else:
        jk.neopixel_clear(NEO)
    if water > 950 :
        jk.servo_degree(SERVO, 90)
        time.sleep(1)
    else:
        jk.servo_degree(SERVO, 0)
        time.sleep(1)
        
    jk.lcd_clear()