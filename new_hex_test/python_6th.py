#차량 차단기
#서보모터
from jikko.jikko import *
jk = Pyjikko()
PORT = 'COM3'

jk.serial_connect(PORT)
# jk.start()
SERVO = 8
TRIG = 13
ECHO = 12

jk.lcd_set(0x27, 16, 2)

while True:
    distance = jk.sonic_read(TRIG, ECHO)
    jk.lcd_display(0, 0, str(distance))
    
    time.sleep(1)
    
    if distance < 10:
        jk.servo_degree(SERVO, 90)
        jk.lcd_display(0, 1, 'open')
        time.sleep(1)
    
    if 10 < distance :
        jk.servo_degree(SERVO, 0)
        jk.lcd_display(0, 1, 'close')
        time.sleep(1)
        
    jk.lcd_clear()

    