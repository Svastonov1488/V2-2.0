import base64


def decode_base64(data):
    if not data:
        return None

    try:
        data = data.strip()

        padding = "=" * (-len(data) % 4)

        decoded = base64.b64decode(
            data + padding,
            validate=True
        )

        return decoded.decode("utf-8")

    except (ValueError, UnicodeDecodeError):
        return None
