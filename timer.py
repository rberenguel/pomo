# Rotation-controlled Pomodoro timer for the M5Stack Core2

# The most interesting part is the sensor fusion algorithm to detect orientation.
# This has all mostly been done by Gemini, although Gemini has a hard time with
# the M5Stack APIs. 
#
# After trying myself, I agree with Gemini.
# Unless I'm mistaken, for this I installed the UIFlow2 version 2.3.3 or 2.3.4
#
# It does nothing fancy, but the usage of machine is important.

import M5
from M5 import Widgets, Imu, Touch, BtnA, BtnC
import time
import machine
import struct
from math import sqrt, atan2, asin, degrees, radians

# --- Sensor Fusion Class ---
class Fusion:
    def __init__(self):
        self.pitch, self.roll, self.yaw = 0.0, 0.0, 0.0
        self.q = [1.0, 0.0, 0.0, 0.0]
        self.kp, self.ki = 0.8, 0.05
        self.e_int = [0.0, 0.0, 0.0]

    def update(self, accel, gyro, dt):
        ax, ay, az = accel
        gx, gy, gz = radians(gyro[0]), radians(gyro[1]), radians(gyro[2])
        q1, q2, q3, q4 = self.q
        norm = sqrt(ax * ax + ay * ay + az * az)
        if norm == 0.0: return
        norm = 1.0 / norm; ax *= norm; ay *= norm; az *= norm
        vx = 2.0 * (q2 * q4 - q1 * q3); vy = 2.0 * (q1 * q2 + q3 * q4); vz = q1 * q1 - q2 * q2 - q3 * q3 + q4 * q4
        ex = (ay * vz - az * vy); ey = (az * vx - ax * vz); ez = (ax * vy - ay * vx)
        if self.ki > 0.0:
            self.e_int[0] += ex * dt; self.e_int[1] += ey * dt; self.e_int[2] += ez * dt
        else:
            self.e_int = [0.0, 0.0, 0.0]
        gx += self.kp * ex + self.ki * self.e_int[0]; gy += self.kp * ey + self.ki * self.e_int[1]; gz += self.kp * ez + self.ki * self.e_int[2]
        q1 += (-q2 * gx - q3 * gy - q4 * gz) * 0.5 * dt; q2 += (q1 * gx + q3 * gz - q4 * gy) * 0.5 * dt
        q3 += (q1 * gy - q2 * gz + q4 * gx) * 0.5 * dt; q4 += (q1 * gz + q2 * gy - q3 * gx) * 0.5 * dt
        norm = 1.0 / sqrt(q1 * q1 + q2 * q2 + q3 * q3 + q4 * q4)
        self.q = [q * norm for q in [q1, q2, q3, q4]]
        
        # --- FORMULAS SWAPPED HERE ---
        # Pitch now gets the full +/- 180 degree calculation
        self.pitch = degrees(atan2(2.0 * (self.q[0] * self.q[1] + self.q[2] * self.q[3]), 1.0 - 2.0 * (self.q[1] * self.q[1] + self.q[2] * self.q[2])))
        # Roll gets the limited +/- 90 degree calculation
        self.roll = degrees(asin(2.0 * (self.q[0] * self.q[2] - self.q[3] * self.q[1])))
        
        self.yaw = degrees(atan2(2.0 * (self.q[0] * self.q[3] + self.q[1] * self.q[2]), 1.0 - 2.0 * (self.q[2] * self.q[2] + self.q[3] * self.q[3])))

# -- Configuration
STATE_IDLE, STATE_RUNNING = 0, 1
DURATIONS = [("5 min", 5 * 60), ("25 min", 25 * 60), ("10 min", 10 * 60), ("10 sec", 10)]
INACTIVITY_TIMEOUT_MS = 15000

# -- Global State & UI
remaining_seconds, current_state, selected_duration_index = 0, STATE_IDLE, 1
last_interaction_time, last_imu_update = 0, 0
time_label, battery_label, btnA_label, btnC_label = None, None, None, None
was_touched, fuse, current_rotation = False, Fusion(), 0
time_label_x, time_label_y = 0, 0

# -- RTC Memory Setup
RTC_FORMAT = "IIII"; rtc = machine.RTC()

# -----------------------------------------------------------------------------
# 1. State Management & Power
# -----------------------------------------------------------------------------
def save_state():
    rtc.memory(struct.pack(RTC_FORMAT, int(remaining_seconds), current_state, selected_duration_index, int(time.time())))

def load_state():
    data = rtc.memory()
    return struct.unpack(RTC_FORMAT, data) if len(data) == struct.calcsize(RTC_FORMAT) else (0, STATE_IDLE, 1, 0)

def clear_state_and_shutdown():
    rtc.memory(b''); Widgets.fillScreen(0x000000); time.sleep(1.5); M5.Power.powerOff()

def go_to_sleep():
    if remaining_seconds > 0:
        save_state()
        M5.Power.deepSleep(int(remaining_seconds * 1000000))


# -----------------------------------------------------------------------------
# 2. UI Handling
# -----------------------------------------------------------------------------
def redraw_ui(new_rotation=-1):
    global time_label, battery_label, btnA_label, btnC_label
    Widgets.fillScreen(0x000000)
    M5.Display.clear()
    battery_label = Widgets.Label("", 10, 10, font=Widgets.FONTS.ASCII7)
    time_label = Widgets.Label("", time_label_x, time_label_y,  text_c=0xFFFF00)
    btnA_label = Widgets.Label("", 35, 215)
    btnC_label = Widgets.Label("", 250, 215)
    update_ui_text(new_rotation) #fix

def update_ui_text(new_index=-1):
    if battery_label is None:
        handle_screen_rotation()
        redraw_ui(new_index)
    battery_label.setText(f"{M5.Power.getBatteryLevel()}%")
    if current_state == STATE_IDLE:
        mins, secs = divmod(DURATIONS[selected_duration_index][1], 60)
        
        M5.Display.setTextColor(M5.Display.COLOR.ORANGE)
        if new_index == 0 or new_index == 2 or new_index == -1:
            M5.Display.setTextSize(3)
            M5.Display.drawString(f"{mins:02d}:{secs:02d}", 12, 100)
        else:
            M5.Display.setTextSize(4)
            M5.Display.drawString(f"{mins:02d}:{secs:02d}", 20, 70)
        #time_label.setText(f"{mins:02d}:{secs:02d}")
        #btnA_label.setText("") # Start
        #btnC_label.setText("")
        BtnA.setCallback(type=BtnA.CB_TYPE.WAS_CLICKED, cb=lambda s: start_timer())
        BtnC.setCallback(type=BtnC.CB_TYPE.WAS_CLICKED, cb=lambda s: poweroff())
    else:  # STATE_RUNNING
        mins, secs = divmod(int(remaining_seconds), 60)
        M5.Display.setTextSize(4)
        M5.Display.setTextColor(M5.Display.COLOR.ORANGE)
        if new_index == 0 or new_index == 2:
            M5.Display.setTextSize(3)
            M5.Display.drawString(f"{mins:02d}:{secs:02d}", 12, 100)
        else:
            M5.Display.setTextSize(4)
            M5.Display.drawString(f"{mins:02d}:{secs:02d}", 20, 70)
        #time_label.setText(f"{mins:02d}:{secs:02d}")
        #btnA_label.setText("") # Sleep
        #btnC_label.setText("") # Cancel
        BtnA.setCallback(type=BtnA.CB_TYPE.WAS_CLICKED, cb=lambda s: continue_timer())
        BtnC.setCallback(type=BtnC.CB_TYPE.WAS_CLICKED, cb=cancel_timer_cb)

def poweroff():
    global powering_off
    powering_off = True
    
    Widgets.fillScreen(0x0000)
    Widgets.setRotation(1)
    time_label = Widgets.Label("", 15, 70, font=Widgets.FONTS.DejaVu40, text_c=0xFFFF00)
    time_label.setText("Powering off...")
    M5.update()
    time.sleep(1.5)
    clear_state_and_shutdown()

# -----------------------------------------------------------------------------
# 3. Actions & Input Handling
# -----------------------------------------------------------------------------
def update_interaction_time():
    global last_interaction_time; last_interaction_time = time.ticks_ms()

def start_timer():
    global current_state, remaining_seconds
    update_interaction_time()
    current_state = STATE_RUNNING
    remaining_seconds = DURATIONS[selected_duration_index][1]
    update_ui_text()
    go_to_sleep()

def continue_timer():
    update_interaction_time(); go_to_sleep()

def cancel_timer_cb(state):
    global current_state, remaining_seconds, selected_duration_index
    update_interaction_time()
    current_state = STATE_IDLE
    remaining_seconds = 0
    save_state()
    update_ui_text(selected_duration_index)

def handle_imu_selection():
    global selected_duration_index
    # Get raw accelerometer data to determine the mode (flat or vertical)
    ax, ay, az = Imu.getAccel()
    new_index = selected_duration_index

    # Mode 1: Device is mostly flat (screen up or down)
    if abs(az) > 0.8:
        return
        pitch = fuse.pitch  # Use the fusion pitch we fixed before
        if -45 <= pitch <= 45: new_index = 3     # Upside down
        elif 45 < pitch < 135: new_index = 0     # Tilted left
        elif -135 < pitch < -45: new_index = 2   # Tilted right
        else: new_index = 1                      # Upright
    # Mode 2: Device is mostly vertical
    else:
        # Calculate angle of gravity in the screen plane
        vertical_angle = degrees(atan2(ax, -ay))
        if -45 <= vertical_angle <= 45: new_index = 3     # Standing on top edge
        elif 45 < vertical_angle < 135: new_index = 2     # Standing on right edge
        elif -135 < vertical_angle < -45: new_index = 0   # Standing on left edge
        else: new_index = 1                      # Standing on bottom edge

    if new_index != selected_duration_index:
        selected_duration_index = new_index
        update_interaction_time()
        update_ui_text(new_index)

def handle_screen_rotation(to=None):
    global current_rotation, time_label_x, time_label_y
    if to is not None:
        new_rotation = to
        current_rotation = new_rotation
        if to == 3:
            time_label_x, time_label_y = 52, 90
        if to == 2:
            time_label_x, time_label_y = 10, 120
        if to == 1:
            time_label_x, time_label_y = 52, 90
        if to == 0:
            time_label_x, time_label_y = 10, 120
        M5.Lcd.setRotation(current_rotation)
        redraw_ui(new_rotation)
        return
    ax, ay, az = Imu.getAccel()
    new_rotation = current_rotation

    # Mode 1: Device is mostly flat
    if abs(az) > 0.8:
        return # Flat case
        pitch = fuse.pitch
        if -45 <= pitch <= 45: new_rotation, time_label_x, time_label_y = 1, 52, 90
        elif 45 < pitch < 135: new_rotation, time_label_x, time_label_y = 2, 10, 120
        elif -135 < pitch < -45: new_rotation, time_label_x, time_label_y = 0, 10, 120
        else: new_rotation, time_label_x, time_label_y = 3, 52, 90
    # Mode 2: Device is mostly vertical
    else:
        # Vertical case
        vertical_angle = degrees(atan2(ax, -ay))
        if -45 <= vertical_angle <= 45: # Standing on top edge
            new_rotation, time_label_x, time_label_y = 3, 52, 90
        elif 45 < vertical_angle < 135:
            new_rotation, time_label_x, time_label_y = 2, 10, 120
        elif -135 < vertical_angle < -45:
            new_rotation, time_label_x, time_label_y = 0, 10, 120
        else: # Standing on bottom edge
            new_rotation, time_label_x, time_label_y = 1, 52, 90

    if new_rotation != current_rotation:
        current_rotation = new_rotation
        M5.Lcd.setRotation(current_rotation)
        redraw_ui(new_rotation)
    
def handle_touch_action():
    global was_touched
    is_touched = Touch.getCount() > 0
    is_not_btn = Touch.getY() < 200 # 240 pixels vertically

    if is_touched and not was_touched and is_not_btn:
        if current_state == STATE_IDLE: start_timer()
        elif current_state == STATE_RUNNING: continue_timer()
    was_touched = is_touched

def handle_inactivity():
    return
    if time.ticks_diff(time.ticks_ms(), last_interaction_time) > INACTIVITY_TIMEOUT_MS:
        go_to_sleep() if current_state == STATE_RUNNING else clear_state_and_shutdown()

# -----------------------------------------------------------------------------
# 4. Main Setup and Loop
# -----------------------------------------------------------------------------
def setup():
    global remaining_seconds, current_state, selected_duration_index, last_imu_update, powering_off, current_rotation
    powering_off = False
    M5.begin(); update_interaction_time(); last_imu_update = time.ticks_us()
    M5.Display.loadFont("monoid.vlw")
    prev_rem_secs, saved_state, saved_idx, time_at_sleep = load_state()

    if saved_state == STATE_RUNNING and machine.reset_cause() == machine.DEEPSLEEP_RESET:
        current_state, selected_duration_index = saved_state, saved_idx
        current_rotation = saved_idx
        handle_screen_rotation(to=current_rotation)
        remaining_seconds = prev_rem_secs - (time.time() - time_at_sleep if time_at_sleep > 0 else 0)
        if remaining_seconds <= 0:
            remaining_seconds, current_state = 0, STATE_IDLE
            M5.Power.setVibration(120); time.sleep(1.5); M5.Power.setVibration(0)
    else:
        remaining_seconds, current_state = 0, STATE_IDLE
        handle_screen_rotation()

    
    save_state()

def loop():
    global last_imu_update, powering_off, remaining_seconds, current_state, time_label, current_rotation
    handle_screen_rotation()
    M5.update()
    M5.Lcd.setBrightness(90)
    if powering_off:
        return

    now = time.ticks_us()
    dt = time.ticks_diff(now, last_imu_update) / 1000000.0
    last_imu_update = now
    
    fuse.update(Imu.getAccel(), Imu.getGyro(), dt)


    if current_state == STATE_RUNNING:
        remaining_seconds -= dt
        if remaining_seconds <= 0:
            # Timer finished while screen was on
            remaining_seconds, current_state = 0, STATE_IDLE
            M5.Power.setVibration(120); time.sleep(1.5); M5.Power.setVibration(0)
            update_ui_text(current_rotation) # Redraw UI for idle state
        else:
            # Update the time label continuously
            handle_screen_rotation()
            update_ui_text(current_rotation) # Redraw UI for idle state
            #mins, secs = divmod(int(remaining_seconds), 60)
            #if time_label is None:
            #    redraw_ui()
            #time_label.setText(f"{mins:02d}:{secs:02d}")

    elif current_state == STATE_IDLE:
        handle_imu_selection()
    
    handle_screen_rotation()
    handle_touch_action()
    handle_inactivity()
    time.sleep_ms(20)

if __name__ == "__main__":
    setup()
    while True: loop()
