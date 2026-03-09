#초음파자 만들기
#입출력, LCD, 초음파센서
from jikko.jikko import *
jk = Pyjikko()
PORT = 'COM3'

jk.serial_connect(PORT)
# jk.start()

#lcd 초기설정
x = 16
y = 2
jk.lcd_set(0x27, x, y)
'''
while True:
    jk.lcd_display(0, 0, 'hello Jikko')
    time.sleep(1)
    jk.lcd_clear()#화면 지우기
    time.sleep(1)
'''
TRIG = 13
ECHO = 12

while True:
    jk.lcd_display(0, 0, 'sonic ruler')
    jk.lcd_display(0, 1, str(jk.sonic_read(TRIG, ECHO))) #초음파 센서 jk.sonic_read(trig, echo)
    time.sleep(1)
    jk.lcd_clear()
    