#무지개 피아노
# 매핑
from jikko.jikko import *
jk = Pyjikko()

PORT = 'COM3'
NEO = 7
RX = 10
TX = 11
TRIG = 13
ECHO = 12

jk.serial_connect(PORT)
# jk.start()

jk.lcd_set(0x27, 16, 2)
jk.neopixel_set(NEO, 4)
jk.mp3_set(RX, TX)
jk.mp3_volume(2)

#map_value 함수 없어서 임의로 추가
def map_value(x, in_min, in_max, out_min, out_max):
    return int((x - in_min) * (out_max - out_min) / (in_max - in_min) + out_min)

while True:
    distance = jk.sonic_read(TRIG, ECHO)
    bright =map_value(distance, 0, 50, 0, 100)#이전 버전에서는 jk.map_value 내장
    # print("distance =", distance, "bright =", bright)
    jk.lcd_display(0, 0, str(distance))
    jk.lcd_display(0, 1, str(bright))

    # if bright < 100: #첫번째 값 99.9 때문에 종료 피하기 위한 조건 
    jk.neopixel_bright(NEO, bright)

    if 0 < distance < 10 :
        jk.neopixel_display_all(NEO, 255, 0, 0)
        jk.mp3_play_time(4, 1)
    elif 10 < distance < 20:
        jk.neopixel_display_all(NEO, 255, 255, 0)
        jk.mp3_play_time(5, 1)
    elif 20 < distance < 30:
        jk.neopixel_display_all(NEO, 0, 255, 0)
        jk.mp3_play_time(6, 1)
    elif 30 < distance < 40:
        jk.neopixel_display_all(NEO, 128, 0, 128)
        jk.mp3_play_time(7, 1)    
    else:
        jk.neopixel_clear(NEO)

    time.sleep(1)
    jk.lcd_clear()
