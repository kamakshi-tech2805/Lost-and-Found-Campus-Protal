# 🎒 Lost and Found Campus Portal

A web-based application designed to help students and college staff report, search, claim, and recover lost belongings within a college campus.

The platform provides a centralized system for managing lost and found items, suggesting possible matches, verifying ownership, and tracking the return process.

---

## 📌 About the Project

In colleges, students frequently lose personal belongings such as wallets, ID cards, books, mobile phones, calculators, and water bottles.

Traditionally, lost items are reported through WhatsApp groups, notice boards, or verbal communication. These methods are often unorganized and make it difficult to find the rightful owner.

The **Lost and Found Campus Portal** solves this problem by providing a centralized online platform where students can report lost or found items and search for their belongings.

An administrator manages the verification process to ensure that items are returned to their rightful owners.

---

## 🎯 Objectives

- Provide an easy platform to report lost and found items.
- Allow students to search and filter items.
- Suggest possible matches between lost and found reports.
- Verify ownership before handing over an item.
- Track item and claim statuses.
- Identify repeated suspicious or false claims.
- Provide an admin dashboard for managing the complete process.

---

## ✨ Key Features

### 👨‍🎓 Student Features
- User registration and login.
- Report lost items with descriptions and images.
- Report found items.
- Search items by name, category, location, and date.
- View possible matching items.
- Submit ownership claims.
- Track claim and item status.

### 🔐 Admin Features
- Secure admin login.
- View and manage lost and found reports.
- Review submitted claims.
- Verify item ownership.
- Approve or reject claims.
- Monitor users with repeated false claims.
- Manage users and item records.
- Confirm successful item returns.

### 🤖 Automatic Matching
The system compares item information such as:
- Item name
- Category
- Color
- Description
- Location
- Date

It suggests possible matches to help students find their belongings. A matching suggestion is not proof of ownership; administrator verification is still required.

---

## 🔄 Project Workflow

1. Student registers and logs into the portal.
2. Student reports a lost or found item.
3. The system stores the item information.
4. Students search for relevant items.
5. The system suggests possible matches.
6. The owner submits a claim.
7. The administrator verifies ownership.
8. The administrator approves or rejects the claim.
9. The finder hands over the item to the rightful owner.
10. The administrator updates the final status to **Returned**.

---

## 🛠️ Technology Stack

The following is the proposed technology stack. Update it according to the technologies actually used in your implementation.

| Technology | Purpose |
|---|---|
| HTML5 | Webpage structure |
| CSS3 | Styling and layout |
| JavaScript | Frontend interactions |
| Bootstrap | Responsive user interface |
| Python | Backend programming |
| Flask | Web application framework |
| MySQL | Database management |

---

## 📂 Project Structure

A suggested project folder structure:

```text
Lost-and-Found-Campus-Portal/
│
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── .env
├── .gitignore
│
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── script.js
│   └── uploads/
│
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── report_lost.html
│   ├── report_found.html
│   ├── search.html
│   ├── claims.html
│   └── admin_dashboard.html
│
└── database/
    └── schema.sql
```

*Note: This is an example structure. Your actual folders and filenames may differ.*

---

## ⚙️ Installation and Setup

Follow these steps to run the project locally.

### Step 1: Clone the Repository

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
```

### Step 2: Navigate to the Project Folder

```bash
cd Lost-and-Found-Campus-Portal
```

### Step 3: Create a Virtual Environment

```bash
python -m venv venv
```

### Step 4: Activate the Virtual Environment

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### Step 5: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 6: Configure Environment Variables

Create a `.env` file in the project root directory.

Example:

```env
SECRET_KEY=your_secret_key
DATABASE_URL=your_database_connection
```

Replace the example values with your actual configuration.

### Step 7: Configure the Database

- Install and start MySQL.
- Create the project database.
- Execute your database schema or initialization script.
- Configure the database connection in your application.

### Step 8: Run the Application

```bash
python app.py
```

Open your browser and visit:

```text
http://127.0.0.1:5000/
```

---

## 🗄️ Database Modules

The application can use the following database tables:

| Table | Description |
|---|---|
| USER | Stores student and admin details |
| ITEM | Stores lost and found item information |
| CLAIM | Stores ownership claim details |
| MATCH | Stores possible item matches |
| NOTIFICATION | Stores user notifications |
| CLAIM_HISTORY | Tracks claim-related activities |

---

## 📊 Item Status Management

The system tracks the item recovery process using these statuses:

| Status | Description |
|---|---|
| Lost | Item has been reported missing |
| Found | Item has been reported as found |
| Under Review | Ownership claim is being verified |
| Claimed | Claim has been approved |
| Returned | Item has been handed over to its owner |

---

## 🧪 Sample Testing Scenario

Consider the following example:

- **Ravi:** A student who loses his black leather wallet in the college library.
- **Karan:** A student who finds a black leather wallet and reports it.
- **Admin:** Reviews and verifies the ownership claim.

### Testing Process

1. Ravi reports his wallet as lost.
2. Karan reports the wallet as found.
3. The system suggests a possible match.
4. Ravi submits an ownership claim.
5. Admin verifies Ravi's ownership details.
6. Admin approves the claim.
7. Karan returns the wallet to Ravi.
8. Admin updates the status to Returned.

This scenario demonstrates the complete workflow of the application.

---

## 🔒 Security Considerations

- Store passwords using secure password hashing.
- Use role-based access control for students and administrators.
- Keep private ownership details hidden from public listings.
- Validate user input on the server.
- Protect uploaded files and restrict file types and sizes.
- Never upload API keys, passwords, or secret configuration files to GitHub.
- Use `.gitignore` to exclude `.env`, virtual environments, and generated files.

---

## 🚀 Future Enhancements

- AI-based image recognition for finding similar items.
- Email and SMS notifications.
- QR-code-based item identification.
- Mobile application integration.
- Advanced fraud detection.
- Real-time notifications.
- Multi-college support.
- Analytics dashboard for administrators.

---

## 🎯 Expected Outcome

The Lost and Found Campus Portal aims to make campus item recovery faster, easier, and more organized by connecting students who lose belongings with students who find them.

It reduces communication gaps, improves ownership verification, and provides a transparent process for managing lost and found items.

---

## 👩‍💻 Project Information

**Project Name:** Lost and Found Campus Portal

**Project Domain:** Web Development

**Project Type:** College Academic Project

**Developed By:** [Your Name]

**Institution:** [Your College Name]

---

## 📜 License

This project is developed for educational and academic purposes.

