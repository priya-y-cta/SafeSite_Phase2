import os
from dotenv import load_dotenv
from twilio.rest import Client

# ✅ Force load the .env file using absolute path
env_path = os.path.join(os.path.dirname(__file__), ".env")
print(f"🔍 Loading environment from: {env_path}")
load_dotenv(dotenv_path=env_path)

# ✅ Print all environment variables to confirm loading
print("TWILIO_ACCOUNT_SID:", os.getenv("TWILIO_ACCOUNT_SID"))
print("TWILIO_PHONE_NUMBER:", os.getenv("TWILIO_PHONE_NUMBER"))
print("ALERT_PHONE_NUMBER:", os.getenv("ALERT_PHONE_NUMBER"))

account_sid = os.getenv("TWILIO_ACCOUNT_SID")
auth_token = os.getenv("TWILIO_AUTH_TOKEN")
twilio_number = os.getenv("TWILIO_PHONE_NUMBER")
alert_number = os.getenv("ALERT_PHONE_NUMBER")

# ✅ Check for missing values
if not account_sid or not auth_token or not twilio_number or not alert_number:
    print("❌ Some environment variables are missing. Check your .env file formatting.")
    exit()

client = Client(account_sid, auth_token)

try:
    call = client.calls.create(
        to=alert_number,
        from_=twilio_number,
        twiml='<Response><Say voice="alice">This is a test call from your SafeSite PPE Detector project. Everything is working fine.</Say></Response>'
    )
    print(f"✅ Call placed successfully! SID: {call.sid}")
except Exception as e:
    print(f"❌ Error: {e}")
