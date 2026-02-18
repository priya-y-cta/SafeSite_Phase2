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
import pyttsx3  # For audio alerts
from twilio.rest import Client #for making calls

# Load environment variables from .env file
load_dotenv()

sender_email = os.getenv("SENDER_EMAIL")
receiver_email = os.getenv("RECEIVER_EMAIL")
email_password = os.getenv("EMAIL_PASSWORD")

# -------------------- Helper Functions -------------------- #

def draw_text_with_background(frame, text, position, font_scale=0.4, color=(255, 255, 255), thickness=1, bg_color=(0, 0, 0), alpha=0.7, padding=5):
    font = cv2.FONT_HERSHEY_SIMPLEX
    text_size = cv2.getTextSize(text, font, font_scale, thickness)[0]
    text_width, text_height = text_size

    overlay = frame.copy()
    x, y = position
    cv2.rectangle(overlay, (x - padding, y - text_height - padding), (x + text_width + padding, y + padding), bg_color, -1)
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
    cv2.putText(frame, text, (x, y), font, font_scale, color, thickness)

def send_email_alert(image_path, missing_ppe_list):
    message = MIMEMultipart()
    message["From"] = sender_email
    message["To"] = receiver_email
    message["Subject"] = f"Alert: Missing PPE - {', '.join(missing_ppe_list)}"
    
    body = f"A person was detected without the following PPE: {', '.join(missing_ppe_list)}.\nPlease find the attached frame."
    message.attach(MIMEText(body, "plain"))
    
    with open(image_path, "rb") as attachment:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(attachment.read())
        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f"attachment; filename={image_path}")
        message.attach(part)
    
    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender_email, email_password)
            server.sendmail(sender_email, receiver_email, message.as_string())
        print("✅ Email alert sent with attachment.")
    except Exception as e:
        print(f"❌ Failed to send email: {e}")

def send_email_in_background(image_path, missing_ppe_list):
    email_thread = threading.Thread(target=send_email_alert, args=(image_path, missing_ppe_list))
    email_thread.start()

def play_audio_alert(missing_ppe_list):
    engine = pyttsx3.init()
    message = f"Alert! Missing PPE detected: {', '.join(missing_ppe_list)}"
    engine.say(message)
    engine.runAndWait()

def play_audio_in_background(missing_ppe_list):
    audio_thread = threading.Thread(target=play_audio_alert, args=(missing_ppe_list,))
    audio_thread.start()

# -------------------- Friendly Phone Call Alert -------------------- #
last_call_time = 0  # cooldown tracker

def make_call_alert(missing_ppe_list):
    """Make a friendly phone call alert using Twilio with missing PPE details"""
    global last_call_time
    if time.time() - last_call_time < 60:  # 60-second cooldown to avoid spamming
        return

    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_number = os.getenv("TWILIO_PHONE_NUMBER")
    alert_number = os.getenv("ALERT_PHONE_NUMBER")

    client = Client(account_sid, auth_token)

    try:
        # Friendly message with missing PPE details
        ppe_items = ', '.join(missing_ppe_list)
        message = (
            f"Hello! This is a friendly reminder from the safety system. "
            f"We noticed someone is missing the following safety equipment: {ppe_items}. "
            f"Please put on your safety gear properly to stay safe. Thank you!"
        )

        call = client.calls.create(
            to=alert_number,
            from_=twilio_number,
            twiml=f'<Response><Say voice="alice">{message}</Say></Response>'
        )
        print(f"📞 Friendly call alert sent successfully: {call.sid}")
        last_call_time = time.time()
    except Exception as e:
        print(f"❌ Failed to place call: {e}")

# -------------------- Popup Alert -------------------- #
def show_popup_alert(missing_ppe_list):
    popup_window = "PPE Missing Alert"
    cv2.namedWindow(popup_window, cv2.WINDOW_NORMAL)
    height = max(200, 60 + len(missing_ppe_list)*50)
    blank_frame = 255 * np.ones((height, 500, 3), dtype=np.uint8)
    
    y = 60
    for ppe in missing_ppe_list:
        cv2.putText(blank_frame, f"{ppe} Missing!", (20, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)
        y += 50

    cv2.imshow(popup_window, blank_frame)
    cv2.waitKey(1000)
    cv2.destroyWindow(popup_window)

# -------------------- Main Function -------------------- #
def main():
    model = YOLO("Model/ppe.pt")  # your trained PPE model
    cap = cv2.VideoCapture(0)
    
    if not cap.isOpened():
        print("Error: Unable to access the webcam.")
        return

    print("Press 'q' to exit.")

    colors = [
        (255, 0, 0),    # Hardhat
        (0, 255, 0),    # Mask
        (128, 128, 0),  # Safety Vest
        (0, 128, 128),  # Gloves
        (128, 0, 128),  # Boots
        (0, 255, 255),  # Goggles
        (255, 0, 255),  # Ear Protection
        (0, 0, 255),    # Person
    ]

    last_email_time = time.time()
    email_cooldown = 3  # seconds
    email_sent_flag = False
    email_sent_time = 0
    last_missing_ppe = set()  # track last missing PPE to avoid repeated alerts

    cv2.namedWindow("YOLOv8 Annotated Feed", cv2.WINDOW_NORMAL)

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Error: Unable to read from the webcam.")
            break

        # Initialize counts and flags
        hardhat_count = vest_count = mask_count = person_count = 0
        gloves_count = boots_count = goggles_count = ear_count = 0
        hardhat_detected = vest_detected = mask_detected = person_detected = False
        gloves_detected = boots_detected = goggles_detected = ear_detected = False

        results = model(frame, conf=0.25)

        for result in results:
            if result.boxes is not None:
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    confidence = box.conf[0]
                    cls = int(box.cls[0])
                    label_name = model.names[cls].lower()
                    label = f"{model.names[cls]} ({confidence:.2f})"
                    color = colors[cls % len(colors)]

                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    draw_text_with_background(frame, label, (x1, y1 - 10), font_scale=0.4, color=(255,255,255), bg_color=color, alpha=0.8, padding=4)

                    # Update counts and flags
                    if label_name in ["hardhat", "helmet"]:
                        hardhat_count += 1
                        hardhat_detected = True
                    elif label_name in ["safety vest", "vest"]:
                        vest_count += 1
                        vest_detected = True
                    elif label_name in ["mask", "face mask"]:
                        mask_count += 1
                        mask_detected = True
                    elif label_name in ["gloves"]:
                        gloves_count += 1
                        gloves_detected = True
                    elif label_name in ["boots"]:
                        boots_count += 1
                        boots_detected = True
                    elif label_name in ["goggles"]:
                        goggles_count += 1
                        goggles_detected = True
                    elif label_name in ["ear protection", "earmuffs"]:
                        ear_count += 1
                        ear_detected = True
                    elif label_name == "person":
                        person_count += 1
                        person_detected = True

        # Check missing PPE
        missing_ppe = set()
        if person_detected:
            if not hardhat_detected:
                missing_ppe.add("Hardhat")
            if not vest_detected:
                missing_ppe.add("Safety Vest")
            if not mask_detected:
                missing_ppe.add("Mask")
            if not gloves_detected:
                missing_ppe.add("Gloves")
            if not boots_detected:
                missing_ppe.add("Boots")
            if not goggles_detected:
                missing_ppe.add("Goggles")
            if not ear_detected:
                missing_ppe.add("Ear Protection")

        # Trigger alert only if missing PPE changed
        if missing_ppe != last_missing_ppe and (time.time() - last_email_time) >= email_cooldown:
            if missing_ppe:
                print(f"⚠ ALERT: Missing PPE: {', '.join(missing_ppe)}")
                image_path = "missing_ppe_frame.jpg"
                cv2.imwrite(image_path, frame)

                # Send email
                send_email_in_background(image_path, list(missing_ppe))
                # Show popup
                show_popup_alert(list(missing_ppe))
                # Play audio alert
                play_audio_in_background(list(missing_ppe))
                # Make friendly phone call alert
                make_call_alert(list(missing_ppe))

                email_sent_flag = True
                email_sent_time = time.time()
                last_email_time = time.time()

            last_missing_ppe = missing_ppe.copy()

        # Display sideboard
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

        if email_sent_flag and (time.time() - email_sent_time) < 5:
            draw_text_with_background(frame, "Email Sent", (frame.shape[1]-150,30), font_scale=0.5, color=(0,255,0), bg_color=(0,0,0), alpha=0.8, padding=5)

        resized_frame = cv2.resize(frame, (640,480), interpolation=cv2.INTER_LINEAR)
        cv2.imshow("YOLOv8 Annotated Feed", resized_frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
