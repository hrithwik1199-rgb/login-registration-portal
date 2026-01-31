# Secure Flask Login & Registration Portal

A secure Flask-based authentication system** designed with multiple security layers to protect user accounts and sensitive data.  
This project demonstrates how modern authentication mechanisms and defensive security practices can be implemented in a Flask web application.

---

## Key Features

### Authentication
- User registration and login
- Password hashing using Werkzeug
- Email-based OTP verification for account activation
- Secure logout and session handling

### Password Protection
- Strong password policy enforcement
- Password strength evaluation using `zxcvbn`
- Password breach detection using Have I Been Pwned (HIBP)
- Secure password reset using OTP verification

### Security Features
- CSRF protection using Flask-WTF
- Rate limiting using Flask-Limiter
- CAPTCHA validation to prevent automated attacks
- Generic error messages to prevent user enumeration
- OTP expiry and retry limits
- One-time OTP usage to prevent replay attacks
- Session idle timeout with automatic logout
- Cache-control headers for sensitive pages

### Email Security
- OTP and security alerts sent via SendGrid
- Account recovery notifications

## Database
- DynamoDB backend (AWS compatible)
- Secure and conditional database updates

---

## Security Threats Mitigated

| Threat | Mitigation |
|------|-----------|
| Brute-force login | Rate limiting and account lockout |
| Credential stuffing | Breached password detection |
| CSRF attacks | CSRF tokens on all forms |
| OTP brute-force | OTP retry limits and expiry |
| OTP replay | One-time OTP validation |
| Session hijacking | Session timeout and logout |
| User enumeration | Generic authentication responses |
| Bot attacks | CAPTCHA and rate limiting |

---

## Project Structure

login-registration-portal/
│
├── app.py
├── requirements.txt
├── check_dynamodb.py
├── create_tables.py
├── delete_key.json
├── .gitignore
│
├── static/
│ ├── hacker.css
│ ├── matrix.js
│ ├── register.css
│ ├── register.js
│ ├── terminal.js
│ └── zxcvbn.js
│
├── templates/
│ ├── login.html
│ ├── register.html
│ ├── forgot_password.html
│ ├── verify_otp.html
│ ├── verify_reset.html
│ ├── reset_password.html
│ ├── access_granted.html
│ └── dashboard.html
│
└── README.md

## ⚙️ How to Run the Project

1. Clone the repository

git clone https://github.com/hrithwik1199-rgb/login-registration-portal.git
cd login-registration-portal

2. Create and activate virtual environment

python -m venv venv
venv\Scripts\activate

3. Install dependencies

pip install -r requirements.txt

4. Set environment variables

SECRET_KEY=your_secret_key
SENDGRID_API_KEY=your_sendgrid_api_key
SENDER_EMAIL=your_email_address

5. Run the application

python app.py

Open in browser: http://127.0.0.1:5000

⚠️ Important Notes

- This project uses Flask’s development server (not recommended for production)
- Secrets must be stored using environment variables
- Rate limiting should use a persistent backend in production
- HTTPS should be enabled before public deployment

🎓 Purpose

- This project was built for:
- Learning secure authentication design
- Demonstrating cybersecurity best practices
- Academic and portfolio use

👨‍💻 Author

Hrithwik Hari
Cybersecurity & Backend Development Enthusiast

📜 License

This project is intended for educational and demonstration purposes.

## ✅ FINAL COMMANDS (AFTER PASTING)

git add README.md
git commit -m "Add professional project README"
git push


