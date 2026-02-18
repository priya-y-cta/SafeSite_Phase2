# webcam.py
import os
from dotenv import load_dotenv
import cv2
import time
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from ultralytics import YOLO
import threading
import numpy as np
import pyttsx3
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException
from twilio.twiml.voice_response import VoiceResponse
from deepface import DeepFace
import csv
from datetime import datetime
import threading

def send_email_in_background(image_path, missing_ppe_list, email, name):
    thread = threading.Thread(
        target=send_email_alert,
        args=(image_path, missing_ppe_list, email, name)
    )
    thread.daemon = True
    thread.start()


# -------------------- Load environment variables -------------------- #
load_dotenv()
SENDER_EMAIL = os.getenv("SENDER_EMAIL")        # e.g. youremail@gmail.com
RECEIVER_EMAIL = os.getenv("RECEIVER_EMAIL")    # default manager email
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")    # Gmail app password (recommended)
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
ALERT_PHONE_NUMBER = os.getenv("ALERT_PHONE_NUMBER")  # default manager phone

# -------------------- Person Mapping -------------------- #
person_email_map = {
    "Chandana": "chandanamr012@gmail.com",
    "Kruthi": "kruthia001@gmail.com",
    "Kavana": "kavanasharthal1@gmail.com",
    "Priya": "priyayelemane@gmail.com"
}
person_phone_map = {
    "Chandana": "+91XXXXXXXXXX",
    "Kruthi": "+91XXXXXXXXXX",
    "Kavana": "+91XXXXXXXXXX",
    "Priya": "+91XXXXXXXXXX"
}

# -------------------- Initialize single TTS engine (thread-safe) -------------------- #
try:
    _audio_engine = pyttsx3.init()
    # slightly slower speech rate for clarity
    try:
        current_rate = _audio_engine.getProperty('rate')
        _audio_engine.setProperty('rate', max(120, current_rate - 20))
    except Exception:
        pass
    _audio_lock = threading.Lock()
except Exception as e:
    print(f"⚠ pyttsx3 init failed: {e}")
    _audio_engine = None
    _audio_lock = None

# -------------------- Helper Functions -------------------- #
def draw_text_with_background(frame, text, position, font_scale=0.4, color=(255,255,255),
                              thickness=1, bg_color=(0,0,0), alpha=0.7, padding=5):
    font = cv2.FONT_HERSHEY_SIMPLEX
    text_size = cv2.getTextSize(text, font, font_scale, thickness)[0]
    text_width, text_height = text_size
    overlay = frame.copy()
    x, y = position
    # ensure rectangle coordinates don't go negative
    x1 = max(0, x - padding)
    y1 = max(0, y - text_height - padding)
    x2 = min(frame.shape[1], x + text_width + padding)
    y2 = min(frame.shape[0], y + padding)
    cv2.rectangle(overlay, (x1, y1), (x2, y2), bg_color, -1)
    cv2.addWeighted(overlay, alpha, frame, 1-alpha, 0, frame)
    cv2.putText(frame, text, (x, y), font, font_scale, color, thickness)

# -------------------- Attendance Once Per Day -------------------- #
attendance_file = 'attendance.csv'
attendance_marked_today = set()
def mark_attendance(name):
    global attendance_marked_today
    today = datetime.now().strftime('%Y-%m-%d')
    if (name, today) in attendance_marked_today:
        return
    file_exists = os.path.isfile(attendance_file)
    try:
        with open(attendance_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(['Name', 'Date', 'Timestamp'])
            time_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            writer.writerow([name, today, time_now])
        attendance_marked_today.add((name, today))
        print(f"📝 Attendance marked for {name} at {time_now}")
    except Exception as e:
        print(f"Failed to mark attendance for {name}: {e}")

# -------------------- Alert Logging -------------------- #
def log_alert(name, alert_type, missing_ppe):
    log_file = 'alerts_log.csv'
    name = name if name else 'kavana'
    time_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        file_exists = os.path.isfile(log_file)
        with open(log_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(['Timestamp', 'Name', 'Alert Type', 'Missing PPE'])
            writer.writerow([time_now, name, alert_type, ', '.join(missing_ppe)])
    except Exception as e:
        print(f"❌ Failed to log alert: {e}")

# -------------------- Email (Inbox-optimized HTML) -------------------- #
# NOTE: signature is (image_path, missing_ppe_list, to_email=None, person_name=None)
def send_email_alert(image_path, missing_ppe_list, to_email=None, person_name=None):
    if not SENDER_EMAIL or not EMAIL_PASSWORD:
        print("Email credentials missing - skipping email alert.")
        return

    recipient = to_email if to_email else RECEIVER_EMAIL
    name_for_email = person_name if person_name else "Employee"
    subject = f"Safety Alert: Missing PPE Detected for {name_for_email}"
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    try:
        # Use simple multipart/alternative (best for inbox delivery)
        msg = MIMEMultipart("alternative")
        msg["From"] = SENDER_EMAIL
        msg["To"] = recipient
        msg["Subject"] = subject

        # TEXT fallback
        text = (
            f"Safety Alert for {name_for_email}\n\n"
            f"Missing PPE: {', '.join(missing_ppe_list)}\n"
            f"Time: {timestamp}\n"
            f"Please wear all required PPE immediately."
        )

        # HTML version
        html = f"""
        <html>
        <body style="font-family: Arial; color:#222;">
            <h3 style="color:#c0392b;">Safety Alert</h3>
            <p><strong>{name_for_email}</strong> is missing these PPE items:</p>
            <ul>
                {''.join(f'<li>{item}</li>' for item in missing_ppe_list)}
            </ul>
            <p><strong>Time:</strong> {timestamp}</p>
            <p>Please wear all required PPE immediately.</p>
        </body>
        </html>
        """

        msg.attach(MIMEText(text, "plain"))
        msg.attach(MIMEText(html, "html"))

        # Image attachment
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(f.read())
            encoders.encode_base64(part)
            part.add_header("Content-Disposition", f'attachment; filename="{os.path.basename(image_path)}"')
            msg.attach(part)

        # Send mail (Gmail inbox safe)
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(SENDER_EMAIL, EMAIL_PASSWORD)
            server.sendmail(SENDER_EMAIL, recipient, msg.as_string())

        print(f"Email sent to {recipient}")
        log_alert(name_for_email, "Email", missing_ppe_list)

    except Exception as e:
        print("Email sending failed:", e)


# -------------------- SMS -------------------- #
def send_sms_alert(missing_ppe_list, to_number=None, person_name=None):
    if not (TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_PHONE_NUMBER):
        return
    client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    receiver = to_number if to_number else ALERT_PHONE_NUMBER
    text = f"⚠ Safety Alert for {person_name}: Missing PPE - {', '.join(missing_ppe_list)}"
    try:
        msg = client.messages.create(body=text, from_=TWILIO_PHONE_NUMBER, to=receiver)
        print(f"📩 SMS sent to {receiver}: {msg.sid}")
        log_alert(person_name, 'SMS', missing_ppe_list)
    except Exception as e:
        print(f"❌ SMS failed: {e}")


# -------------------- Call -------------------- #
last_call_time = {}
alert_cooldown_seconds = 15  # cooldown per person for calls/SMS/email triggers
def can_send_alert(person_name):
    if not person_name:
        person_name = "Unknown"
    current_time = time.time()
    last_time = last_call_time.get(person_name, 0)
    if current_time - last_time >= alert_cooldown_seconds:
        last_call_time[person_name] = current_time
        return True
    return False

def _place_call_async(client, to_number, twiml, person_name, missing_ppe_list):
    """Place the Twilio call in a background thread and log exceptions."""
    try:
        call = client.calls.create(to=to_number, from_=TWILIO_PHONE_NUMBER, twiml=twiml)
        print(f"📞 Call alert sent to {to_number}: {call.sid}")
        log_alert(person_name if person_name else to_number, 'Call', missing_ppe_list)
    except TwilioRestException as tre:
        print(f"❌ Twilio call error: {tre}")
    except Exception as e:
        print(f"❌ Failed to place call: {e}")

def make_call_alert(missing_ppe_list, to_number=None, person_name=None):
    """
    Place a call using Twilio. NOTE: cooldown is expected to be handled by caller (main()).
    This function will not re-check the cooldown to avoid double-blocking.
    """
    # Debug: function entry
    print(f"🟢 make_call_alert triggered for {person_name} with {missing_ppe_list}")

    if not (TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_PHONE_NUMBER):
        print("Twilio credentials missing - skipping call.")
        return

    receiver = to_number if to_number else ALERT_PHONE_NUMBER
    if not receiver:
        print("No target phone number available for call; skipping.")
        return

    # basic validation: ensure +countryformat (very simple check)
    if not isinstance(receiver, str) or not receiver.startswith('+'):
        print(f"Warning: phone number '{receiver}' may be invalid. Attempting to call anyway...")

    ppe_items = ', '.join(missing_ppe_list) if missing_ppe_list else "safety equipment"
    name_part = f"{person_name}, " if person_name else ""
    spoken_text = f"Hello. {name_part}you are missing the following items: {ppe_items}. Please wear them immediately. This is an automated safety alert."

    # generate TwiML safely using VoiceResponse
    try:
        vr = VoiceResponse()
        vr.say(spoken_text, voice='alice', language='en-US')
        twiml_str = str(vr)
    except Exception as e:
        print(f"❌ Failed to build TwiML: {e}")
        twiml_str = f"<Response><Say>{spoken_text}</Say></Response>"

    try:
        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
        # place the call in a daemon thread so it doesn't block
        threading.Thread(target=_place_call_async, args=(client, receiver, twiml_str, person_name, missing_ppe_list), daemon=True).start()
    except Exception as e:
        print(f"❌ Could not start call thread: {e}")

# -------------------- Dynamic Voice Alerts (includes missing PPE) -------------------- #
# Track last spoken time and whether we've spoken a "new person" message
last_voice_alert_time = {}   # stores last time we spoke for a person
spoken_new_person = set()    # stores which persons we've already used "new" message for
voice_repeat_interval = 5    # seconds between repeated reminders for same person

def _speak_blocking(message):
    """Blocking speak using the shared engine if available. Thread-safe via lock."""
    if _audio_engine is None:
        print("🔇 Audio engine unavailable.")
        return
    try:
        if _audio_lock:
            with _audio_lock:
                _audio_engine.say(message)
                _audio_engine.runAndWait()
        else:
            _audio_engine.say(message)
            _audio_engine.runAndWait()
    except Exception as e:
        print(f"⚠ Audio engine error: {e}")

def play_dynamic_voice_alert(person_name, is_new_person, missing_ppe_list=None):
    """Choose message and speak in background (non-blocking to main loop).
       Now includes person's name and missing PPE items in the message.
    """
    if not person_name:
        person_name = "Employee"
    now = time.time()
    last_time = last_voice_alert_time.get(person_name, 0)
    # enforce per-person repeat interval
    if now - last_time < voice_repeat_interval:
        return
    last_voice_alert_time[person_name] = now

    ppe_text = ""
    if missing_ppe_list:
        ppe_text = f" the following items: {', '.join(missing_ppe_list)}"

    if is_new_person:
        message = f"Alert! {person_name}, you are missing{ppe_text}. Please put them on immediately."
    else:
        message = f"Reminder! {person_name}, you are still missing{ppe_text}. Please wear them now."

    threading.Thread(target=_speak_blocking, args=(message,), daemon=True).start()
    print(f"🔊 Voice alert queued for {person_name}: {'New' if is_new_person else 'Repeat'} - {ppe_text}")

# -------------------- Popup Alert -------------------- #
def show_popup_alert(missing_ppe_list):
    popup_window = "PPE Missing Alert"
    cv2.namedWindow(popup_window, cv2.WINDOW_NORMAL)
    height = max(200, 60 + len(missing_ppe_list) * 50)
    blank_frame = 255 * np.ones((height, 500, 3), dtype=np.uint8)
    y = 60
    for ppe in missing_ppe_list:
        cv2.putText(blank_frame, f"{ppe} Missing!", (20, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        y += 50
    cv2.imshow(popup_window, blank_frame)
    cv2.waitKey(1000)
    try:
        cv2.destroyWindow(popup_window)
    except Exception:
        pass

# -------------------- Face Recognition -------------------- #
def find_face_name_fast(frame, faces_db_path='faces'):
    try:
        small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
        tmp_file = "current_frame.jpg"
        cv2.imwrite(tmp_file, small_frame)
        # DeepFace.find can be slow; run and let it return or raise
        results = DeepFace.find(img_path=tmp_file, db_path=faces_db_path, enforce_detection=False)
        # DeepFace may return a list of DataFrames or a single DataFrame depending on version
        if isinstance(results, list) and len(results) > 0 and not results[0].empty:
            match_path = results[0].iloc[0]['identity']
            name = os.path.splitext(os.path.basename(match_path))[0]
            return name
        elif hasattr(results, 'empty') and not results.empty:
            match_path = results.iloc[0]['identity']
            name = os.path.splitext(os.path.basename(match_path))[0]
            return name
    except KeyboardInterrupt:
        # allow user to interrupt cleanly
        raise
    except Exception as e:
        print(f"DeepFace error (non-fatal): {e}")
    return None

# -------------------- Main Function -------------------- #
def main():
    model_path = "Model/ppe.pt"
    if not os.path.exists(model_path):
        print(f"Model not found at {model_path}. Place your YOLOv8 PPE model there.")
        return

    try:
        model = YOLO(model_path)
    except Exception as e:
        print(f"Error loading YOLO model: {e}")
        return

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Unable to access the webcam.")
        return

    # 2-second initialization delay to avoid immediate false positives
    print("📷 Camera warming up, please wait 2 seconds...")
    time.sleep(2)
    print("📷 Camera ready. Starting detection...")

    print("Press 'q' to exit.")

    colors = [(255,0,0),(0,255,0),(128,128,0),(0,128,128),(128,0,128),(0,255,255),(255,0,255),(0,0,255)]
    last_email_time = 0
    email_cooldown = 3
    email_sent_flag = False
    email_sent_time = 0
    last_missing_ppe = set()
    cv2.namedWindow("YOLOv8 Annotated Feed", cv2.WINDOW_NORMAL)

    frame_count = 0
    face_check_interval = 15
    last_seen_name = None

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Error: Unable to read from the webcam.")
            break

        frame_count += 1

        # -------------------- PPE Detection -------------------- #
        hardhat_detected = vest_detected = mask_detected = person_detected = gloves_detected = boots_detected = goggles_detected = ear_detected = False
        hardhat_count = vest_count = mask_count = gloves_count = boots_count = goggles_count = ear_count = person_count = 0

        results = model(frame, conf=0.25)
        for result in results:
            if result.boxes is not None:
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    confidence = float(box.conf[0])
                    cls = int(box.cls[0])
                    label_name = model.names[cls].lower()
                    label = f"{model.names[cls]} ({confidence:.2f})"
                    color = colors[cls % len(colors)]
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    draw_text_with_background(frame, label, (x1, y1-10), font_scale=0.4, color=(255,255,255), bg_color=color, alpha=0.8, padding=4)

                    if label_name in ["hardhat", "helmet"]:
                        hardhat_detected = True; hardhat_count += 1
                    elif label_name in ["safety vest", "vest"]:
                        vest_detected = True; vest_count += 1
                    elif label_name in ["mask", "face mask"]:
                        mask_detected = True; mask_count += 1
                    elif label_name in ["gloves"]:
                        gloves_detected = True; gloves_count += 1
                    elif label_name in ["boots"]:
                        boots_detected = True; boots_count += 1
                    elif label_name in ["goggles"]:
                        goggles_detected = True; goggles_count += 1
                    elif label_name in ["ear protection", "earmuffs"]:
                        ear_detected = True; ear_count += 1
                    elif label_name == "person":
                        person_detected = True; person_count += 1

        # Check missing PPE
        missing_ppe = set()
        if person_detected:
            if not hardhat_detected: missing_ppe.add("Hardhat")
            if not vest_detected: missing_ppe.add("Safety Vest")
            if not mask_detected: missing_ppe.add("Mask")
            if not gloves_detected: missing_ppe.add("Gloves")
            if not boots_detected: missing_ppe.add("Boots")
            if not goggles_detected: missing_ppe.add("Goggles")
            if not ear_detected: missing_ppe.add("Ear Protection")

        # Trigger alerts if missing PPE changed (and respect cooldown)
        if missing_ppe != last_missing_ppe and (time.time() - last_email_time) >= email_cooldown:
            if missing_ppe:
                print(f"⚠ ALERT: Missing PPE: {', '.join(missing_ppe)}")
                image_path = "missing_ppe_frame.jpg"
                cv2.imwrite(image_path, frame)
                person_name = last_seen_name if last_seen_name else "Unknown"
                person_email = person_email_map.get(person_name)
                person_phone = person_phone_map.get(person_name)

                # Send email/SMS/call only if can_send_alert respects cooldown
                if can_send_alert(person_name):
                    # send_email_in_background args: (image_path, missing_ppe_list, to_email, person_name)
                    send_email_in_background(image_path, list(missing_ppe), person_email, person_name)
                    send_sms_alert(list(missing_ppe), person_phone, person_name)
                    make_call_alert(list(missing_ppe), person_phone, person_name)
                    show_popup_alert(list(missing_ppe))

                # Dynamic voice alert:
                # is_new_person = True if we haven't used the "new person" message for them yet
                is_new_person = person_name not in spoken_new_person
                if is_new_person:
                    spoken_new_person.add(person_name)
                # Play voice if interval allows and include missing PPE
                play_dynamic_voice_alert(person_name, is_new_person, missing_ppe_list=list(missing_ppe))

                email_sent_flag = True
                email_sent_time = time.time()
                last_email_time = time.time()
            last_missing_ppe = missing_ppe.copy()

        # -------------------- FACE RECOGNITION -------------------- #
        if frame_count % face_check_interval == 0:
            try:
                name = find_face_name_fast(frame, faces_db_path='faces')
                if name:
                    if name != last_seen_name:
                        mark_attendance(name)
                        last_seen_name = name
                        # do not clear spoken_new_person automatically; controlled by set membership
                        # this preserves the "new-person" behavior only for first missing-PPE detection after first sighting
                    # else same person; nothing to change
                else:
                    last_seen_name = None
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"Face recognition runtime error (non-fatal): {e}")

        # -------------------- Display -------------------- #
        sideboard_text = [
            f"Hardhats: {hardhat_count}",
            f"Safety Vests: {vest_count}",
            f"Masks: {mask_count}",
            f"Gloves: {gloves_count}",
            f"Boots: {boots_count}",
            f"Goggles: {goggles_count}",
            f"Ear Protection: {ear_count}",
            f"People: {person_count}"
        ]
        y_position = 30
        for text in sideboard_text:
            draw_text_with_background(frame, text, (10, y_position), font_scale=0.5, color=(255,255,255), bg_color=(0,0,0), alpha=0.7, padding=5)
            y_position += 30

        if last_seen_name:
            draw_text_with_background(frame, f"{last_seen_name} (Present)", (frame.shape[1]-300, 30),
                                      font_scale=0.6, color=(255,255,255), bg_color=(0,128,0), alpha=0.8, padding=6)
        if email_sent_flag and (time.time() - email_sent_time) < 5:
            draw_text_with_background(frame, "Email Sent", (frame.shape[1]-150, 30), font_scale=0.5,
                                      color=(0,255,0), bg_color=(0,0,0), alpha=0.8, padding=5)

        resized_frame = cv2.resize(frame, (800,600), interpolation=cv2.INTER_LINEAR)
        cv2.imshow("YOLOv8 Annotated Feed", resized_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()