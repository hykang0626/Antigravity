#생일케이크
#다중출력, 스피커, MP3
from jikko.jikko import *
jk = Pyjikko()
PORT = 'COM3'
RX = 10
TX = 11
NEO = 7
CDS = A0

jk. serial_connect(PORT)
# jk.start()

jk.lcd_set(0x27, 16, 2)
jk.neopixel_set(NEO, 4)
jk.mp3_set(RX, TX)

jk.mp3_volume(2)
jk.neopixel_bright(NEO, 20)
while True:
    #jk.mp3_play(1)
    light = jk.cds_read(CDS)
    jk.lcd_display(0, 0, str(light))
    if light >= 300:
        jk.mp3_play(3)
        time.sleep(2)
        jk.neopixel_display_all(NEO, 255, 255, 0)
        time.sleep(1)
        jk.neopixel_display_all(NEO, 0, 255, 0)
        time.sleep(1)
    else:
        jk.neopixel_clear(NEO)
        jk.mp3_stop()
    