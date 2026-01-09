import qrcode
import os
from dotenv import load_dotenv

load_dotenv()

def generate_app_qr():
    # Get the app URL from environment or use a default (Render/Railway URL)
    app_url = os.getenv("APP_URL", "https://your-snapshare-app.onrender.com")
    
    print(f"Generating QR code for: {app_url}")
    
    # Create QR code
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(app_url)
    qr.make(fit=True)

    # Create an image from the QR Code instance
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Save the QR code
    qr_path = "app_qr_code.png"
    img.save(qr_path)
    print(f"QR code saved as {qr_path}")

if __name__ == "__main__":
    generate_app_qr()
