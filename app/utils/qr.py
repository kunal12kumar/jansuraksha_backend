"""
QR code generation utilities
"""
import qrcode
import io
import base64
from typing import Optional


def generate_qr_code(data: str, size: int = 10) -> Optional[str]:
    """
    Generate QR code as base64 encoded image
    Returns base64 string that can be used in img src
    """
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=size,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to base64
        buffered = io.BytesIO()
        img.save(buffered, format="PNG")
        img_str = base64.b64encode(buffered.getvalue()).decode()
        
        return f"data:image/png;base64,{img_str}"
    except Exception as e:
        print(f"Error generating QR code: {e}")
        return None


def generate_qr_data(universal_agent_id: str, base_url: str = None) -> str:
    """
    Generate QR code data string for worker verification
    """
    if base_url:
        return f"{base_url}/verify?agent_id={universal_agent_id}"
    return f"JANSURAKSHA:{universal_agent_id}"

