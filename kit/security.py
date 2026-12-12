import base64
import codecs
import hashlib
import ipaddress
import secrets
import string
import unicodedata
import uuid
import zlib

from . import bounded, command, need, tool


@tool(
    "base64 base64-encoder hex-encoder binary-converter ascii-converter octal-converter unicode-converter code-point-converter base32-encoder rot13 morse-code unicode-inspector text-to-binary",
    "Hello",
)
@tool("base64-decode base64-decoder", "SGVsbG8=")
@tool("hex-to-ascii hex-decoder", "48656c6c6f")
@tool("binary-text", "01000001")
def encode(k, t, p, o, d):
    b = t.encode()
    if k in ("base64", "base64-encoder"):
        return base64.b64encode(b).decode()
    if k.startswith("base64-dec"):
        return base64.b64decode(t.strip(), validate=True).decode()
    if k == "base32-encoder":
        return base64.b32encode(b).decode()
    if k == "hex-encoder":
        return b.hex()
    if k.startswith("hex-"):
        return bytes.fromhex(t).decode()
    if k == "binary-text" and not set(t.strip()) - set("01 \n"):
        bits = "".join(t.split())
        if len(bits) % 8:
            raise ValueError("Use eight bits per byte")
        return bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8)).decode()
    if k in ("text-to-binary", "binary-converter", "binary-text"):
        return " ".join(f"{x:08b}" for x in b)
    if k == "octal-converter":
        return " ".join(f"{x:03o}" for x in b)
    if k == "ascii-converter":
        return " ".join(map(str, b))
    if k == "rot13":
        return codecs.encode(t, "rot13")
    if k == "unicode-converter":
        return t.encode("unicode_escape").decode()
    if k == "code-point-converter":
        return " ".join(f"U+{ord(c):04X}" for c in t)
    if k == "morse-code":
        m = dict(
            zip(
                string.ascii_uppercase + string.digits + " ",
                ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. ----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----. /".split(),
                strict=True,
            )
        )
        if set(t) <= set(".-/ "):
            return "".join({v: x for x, v in m.items()}[v] for v in t.split())
        return " ".join(m[c] for c in t.upper())
    return "\n".join(f"U+{ord(c):04X} {c} {unicodedata.name(c, '')}" for c in t)


@tool("number-base-converter base-converter", "255", source_base="10", target_base="16")
@tool("decimal-to-binary decimal-to-hexadecimal", "255")
def base(k, t, p, o, d):
    n = int(t, bounded(o.get("source_base", 10), 2, 36))
    radix = bounded(o.get("target_base", 2 if "binary" in k else 16), 2, 36)
    if n.bit_length() > 4096:
        raise ValueError("Number too long")
    a = abs(n)
    s = ""
    while a:
        a, r = divmod(a, radix)
        s = (string.digits + string.ascii_uppercase)[r] + s
    return ("-" if n < 0 else "") + (s or "0")


@tool("sha1 sha256 sha512 md5 crc32", "abc")
@tool("hash-generator", "abc", algorithm=("sha256", "sha512", "sha1", "md5", "blake2b"))
@tool(
    "file-hash", kind="file", algorithm=("sha256", "sha512", "sha1", "md5", "blake2b")
)
def hashes(k, t, p, o, d):
    if k == "crc32":
        return f"{zlib.crc32(t.encode()):08x}"
    algo = o.get("algorithm", k)
    if k == "file-hash":
        need(p)
        result = {}
        for f in p:
            with f.open("rb") as src:
                result[str(f)] = hashlib.file_digest(src, algo).hexdigest()
        return result
    return hashlib.new(algo, t.encode()).hexdigest()


@tool(
    "password-generator random-string secret-generator random-hex random-base64 nanoid-generator api-key-generator framework-secret-key-generator oauth-token-generator cryptographic-key-generator",
    kind="generate",
    length="32",
)
@tool("passphrase-generator", kind="generate", words="7")
@tool("pin-generator", kind="generate", length="6")
@tool(
    "uuid-generator random-ip random-color test-credit-card-generator", kind="generate"
)
@tool("password-strength", "Example", kind="secret")
def tokens(k, t, p, o, d):
    n = bounded(o.get("length", 32), 1, 4096)
    if k == "test-credit-card-generator":
        return "4242 4242 4242 4242 (test mode only)"
    if k == "uuid-generator":
        return str(uuid.uuid4())
    if k == "random-color":
        return "#" + secrets.token_hex(3)
    if k == "random-ip":
        return str(ipaddress.IPv4Address(secrets.randbits(32)))
    if k == "random-hex":
        return secrets.token_hex(n)
    if k == "random-base64":
        return base64.b64encode(secrets.token_bytes(n)).decode()
    if k == "password-strength":
        from zxcvbn import zxcvbn

        r = zxcvbn(t)
        return {"score_out_of_four": r["score"], "feedback": r["feedback"]}
    if k == "passphrase-generator":
        from zxcvbn.frequency_lists import FREQUENCY_LISTS

        words = [
            x
            for x in FREQUENCY_LISTS["english_wikipedia"]
            if x.isalpha() and 4 <= len(x) <= 9
        ]
        return "-".join(
            secrets.choice(words) for _ in range(bounded(o["words"], 4, 32))
        )
    chars = (
        string.digits
        if k == "pin-generator"
        else string.ascii_letters
        + string.digits
        + ("!@#$%&*+-" if k == "password-generator" else "_-")
    )
    return "".join(secrets.choice(chars) for _ in range(n))


@tool("random-number", kind="generate", minimum="1", maximum="100")
@tool("dice-roller", kind="generate", sides="6", count="2")
@tool("random-picker random-name-picker", "Red\nGreen\nBlue")
def pick(k, t, p, o, d):
    if k == "random-number":
        return secrets.SystemRandom().randint(int(o["minimum"]), int(o["maximum"]))
    if k == "dice-roller":
        return [
            1 + secrets.randbelow(bounded(o["sides"]))
            for _ in range(bounded(o["count"]))
        ]
    return secrets.choice(t.splitlines())


@tool(
    "jwt-inspect jwt-decoder", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhIn0.eA"
)
@tool("jwt-generator", '{"sub":"example"}', kind="secret", secret="")
@tool("totp-generator", kind="secret", secret="")
def auth(k, t, p, o, d):
    import json

    import jwt
    import pyotp

    if k == "totp-generator":
        return pyotp.TOTP(o["secret"]).now()
    if k == "jwt-generator":
        if len(o["secret"]) < 32:
            raise ValueError("Enter a signing secret of at least 32 characters")
        return jwt.encode(json.loads(t), o["secret"], algorithm="HS256")
    return {
        "unverified_header": jwt.get_unverified_header(t),
        "unverified_claims": jwt.decode(t, options={"verify_signature": False}),
    }


@tool("encrypt-text decrypt-text encrypt-file decrypt-file", kind="secret", password="")
def crypt(k, t, p, o, d):
    from cryptography.fernet import Fernet, InvalidToken
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    if not o["password"]:
        raise ValueError("Enter a password")
    file = k.endswith("file")
    if file and need(p).stat().st_size > 64 * 1024**2:
        raise ValueError("Limit is 64 MiB")
    b = p[0].read_bytes() if file else t.encode()
    encrypt = k.startswith("encrypt")
    if not encrypt:
        b = base64.urlsafe_b64decode(b)
    salt = secrets.token_bytes(16) if encrypt else b[:16]
    key = Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(o["password"].encode())
    cipher = Fernet(base64.urlsafe_b64encode(key))
    try:
        out = (
            base64.urlsafe_b64encode(salt + cipher.encrypt(b))
            if encrypt
            else cipher.decrypt(b[16:])
        )
    except InvalidToken:
        raise ValueError("Invalid password or damaged data") from None
    if file:
        (d / ("encrypted.bin" if encrypt else "decrypted.bin")).write_bytes(out)
    else:
        return out.decode()


@tool(
    "key-pair-generator ssh-key-generator rsa-key-generator rsa-key-pair-generator wireguard-key-generator vapid-key-generator",
    kind="secret",
)
@tool("pgp-key-generator", kind="secret", identity="Example <user@example.org>")
def keys(k, t, p, o, d):
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa, x25519

    if k == "pgp-key-generator":
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            g = [
                "gpg",
                "--homedir",
                tmp,
                "--batch",
                "--pinentry-mode",
                "loopback",
                "--passphrase",
                "",
            ]
            command(
                *g,
                "--quick-generate-key",
                "--",
                o["identity"],
                "default",
                "default",
                "1y",
            )
            for name, arg in [
                ("private", "--export-secret-keys"),
                ("public", "--export"),
            ]:
                (d / (name + ".asc")).write_bytes(command(*g, "--armor", arg))
        return
    if k == "wireguard-key-generator":
        key = x25519.X25519PrivateKey.generate()
        return {
            "private": base64.b64encode(key.private_bytes_raw()).decode(),
            "public": base64.b64encode(key.public_key().public_bytes_raw()).decode(),
        }
    if k == "vapid-key-generator":
        key = ec.generate_private_key(ec.SECP256R1())

        def enc(b):
            return base64.urlsafe_b64encode(b).decode().rstrip("=")

        return {
            "private": enc(key.private_numbers().private_value.to_bytes(32, "big")),
            "public": enc(
                key.public_key().public_bytes(
                    s.Encoding.X962, s.PublicFormat.UncompressedPoint
                )
            ),
        }
    key = (
        rsa.generate_private_key(public_exponent=65537, key_size=3072)
        if k.startswith("rsa")
        else ed25519.Ed25519PrivateKey.generate()
    )
    ssh = k.startswith("ssh")
    (d / "private.key").write_bytes(
        key.private_bytes(
            s.Encoding.PEM,
            s.PrivateFormat.OpenSSH if ssh else s.PrivateFormat.PKCS8,
            s.NoEncryption(),
        )
    )
    (d / "public.key").write_bytes(
        key.public_key().public_bytes(s.Encoding.OpenSSH, s.PublicFormat.OpenSSH)
        if ssh
        else key.public_key().public_bytes(
            s.Encoding.PEM, s.PublicFormat.SubjectPublicKeyInfo
        )
    )
