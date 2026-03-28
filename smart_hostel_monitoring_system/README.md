# Smart Hostel Management System

A comprehensive web-based hostel management system with advanced features including real-time crowd monitoring, QR-based digital gate passes, leave management, PG accommodation finder, and essential services recommendation.

## 🎯 System Overview

The Smart Hostel Management System is designed to digitize and automate hostel administration by providing a secure, role-based platform for:
- **Students** - Check-in, leave requests, complaint registration, crowd monitoring
- **Wardens/Admins** - Dashboard, complaint management, student management, fee tracking
- **Parents** - Activity monitoring, complaint tracking, leave approval, fee status

### Key Features

#### 🎫 QR-Based Digital Gate Pass (Main Concept)
- Unique QR code per leave request
- Date-based validation
- One-time use enforcement
- Automatic expiry
- Comprehensive error handling with specific error codes
- Watchman verification at gate entrance
- Parent notification on exit confirmation

#### 👥 Smart Crowd Monitoring
- Real-time crowd level indicators (🟢 Low, 🟡 Medium, 🔴 High)
- Peak time detection and analysis
- Unusual crowd alerts
- Smart suggestions for best times to visit
- 7-14 day trend tracking
- Monthly reports

#### 📋 Leave Management with Dual-Approval
- Student submission with reason and dates
- Parent approval/rejection
- Admin approval/rejection
- Automatic QR code generation
- Gate pass verification
- Exit recording

#### 🏠 Internship/PG Accommodation Finder
- Search by budget range and room type
- Ratings and facilities display
- Scoring-based recommendations
- Contact information

#### 🏪 Nearby Essential Services
- Service types: Grocery, Supermarket, Restaurant, Beauty Parlour, Medical Shop, Clinic, Transport
- Distance-based sorting
- User ratings display
- Contact information

#### 📢 Hostel Notices System
- Warden posting of announcements
- Automatic expiry management
- Student viewing of active notices

#### 💰 Fee Tracking System
- Student fee view
- Parent fee monitoring
- Admin fee management
- Payment status tracking

## 🚀 Installation & Setup

### Prerequisites
- Python 3.7+
- pip (Python package manager)

### Step 1: Install Dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Run the Application
```bash
python app.py
```

### Step 3: Access the System
- **Home:** http://localhost:5000
- **Student Login:** http://localhost:5000/login
- **Warden Login:** http://localhost:5000/warden-login
- **Parent Login:** http://localhost:5000/parent-login

## 🔐 Default Credentials

### Warden (Admin)
- **Username:** `admin`
- **Password:** `admin123`

### Student
- Register at `/register`

### Parent
- Register at `/parent-register`

## 📁 Project Structure

```
smart_hostel_monitoring_system/
├── app.py                          # Main Flask application
├── database.db                     # SQLite database
├── requirements.txt                # Python dependencies
├── README.md                       # This file
├── SYSTEM_GUIDE.md                # Complete user guide
├── NEW_FEATURES.md                # New features summary
├── CROWD_MONITORING_GUIDE.md      # Crowd monitoring documentation
├── static/
│   └── css/
│       └── style.css              # Styling
└── templates/
    ├── index.html                 # Home page
    ├── login.html                 # Student login
    ├── register.html              # Student registration
    ├── warden_login.html          # Warden login
    ├── parent_login.html          # Parent login
    ├── parent_register.html       # Parent registration
    ├── dashboard.html             # Student dashboard
    ├── warden_dashboard.html      # Warden dashboard
    ├── parent_dashboard.html      # Parent dashboard
    ├── checkin.html               # Area check-in
    ├── complaints.html            # Complaint registration
    ├── crowd_dashboard.html       # Crowd monitoring
    ├── crowd_analytics.html       # Detailed analytics
    ├── area_details.html          # Area-specific report
    ├── student_leave_request.html # Leave request form
    ├── student_leave_status.html  # Leave status view
    ├── student_gate_pass_status.html # Gate pass view
    ├── warden_leave_requests.html # Leave approval
    ├── warden_gate_pass_management.html # Gate pass dashboard
    ├── warden_gate_pass_details.html # Gate pass details
    ├── watchman_scan_qr.html      # QR scanner
    ├── watchman_scan_result.html  # Scan result
    ├── pg_finder.html             # PG search
    ├── pg_details.html            # PG details
    ├── nearby_services.html       # Services finder
    ├── hostel_notices.html        # Notices view
    ├── post_notice.html           # Post notice
    ├── student_fee_status.html    # Student fee view
    ├── parent_fee_status.html     # Parent fee view
    ├── warden_fee_management.html # Admin fee view
    └── ... (other templates)
```

## 📊 Database Schema

### Tables
1. **students** - Student information and credentials
2. **parents** - Parent information and credentials
3. **wardens** - Warden/admin credentials
4. **checkins** - Area check-in records
5. **complaints** - Complaint registration
6. **maintenance_logs** - Maintenance tracking
7. **leave_requests** - Leave requests with QR codes and gate pass status
8. **pg_accommodations** - PG listings
9. **essential_services** - Service recommendations
10. **hostel_notices** - Announcements
11. **fee_tracking** - Fee management

## 🔄 Main Workflows

### Leave Request & Gate Pass Workflow
1. Student submits leave request with reason and dates
2. Parent receives notification and approves/rejects
3. Admin reviews and approves/rejects
4. System generates unique QR code for approved leaves
5. Student presents QR code at hostel gate
6. Watchman scans QR code for verification
7. System validates:
   - QR code exists
   - One-time use (not already used)
   - Date validity (within leave period)
   - Exit confirmation status
8. Exit is recorded and gate pass marked as used
9. Parent receives notification of student exit

### Crowd Monitoring Workflow
1. Students check in to areas (Mess, Study Hall, Laundry, Water Point)
2. System records check-in data
3. Real-time crowd level calculated
4. Dashboard displays:
   - Current crowd levels with color indicators
   - Peak usage times
   - Smart suggestions
   - Unusual crowd alerts
5. Warden can view analytics and generate reports

### PG Search Workflow
1. Student opens PG Finder
2. Filters by budget range and room type
3. Views accommodations with ratings and facilities
4. Checks contact information
5. Contacts PG owner directly

## 🔒 Security Features

- Password hashing using Werkzeug
- Session-based authentication
- Role-based access control with decorators
- Unique QR codes per leave
- One-time use enforcement for gate passes
- Date-based validation
- Comprehensive error handling

## 🎨 User Interface

- Responsive design for desktop and mobile
- Color-coded status indicators
- Intuitive navigation
- Real-time data updates
- Print-friendly reports
- Logout buttons on all pages

## 📱 Key Routes

### Student Routes
- `/login` - Student login
- `/register` - Student registration
- `/dashboard` - Crowd status dashboard
- `/checkin` - Check in to areas
- `/complaint` - Report complaints
- `/student/leave-request` - Submit leave request
- `/student/leave-status` - View leave status
- `/student/gate-pass-status` - View gate passes
- `/student/fee-status` - View fee details
- `/student/pg-finder` - Find PG accommodations
- `/student/nearby-services` - Find essential services
- `/notices` - View hostel notices

### Warden Routes
- `/warden-login` - Warden login
- `/warden-dashboard` - Admin dashboard
- `/warden/complaints` - Manage complaints
- `/warden/students` - Manage students
- `/warden/maintenance` - Track maintenance
- `/warden/leave-requests` - Approve leaves
- `/warden/gate-pass-management` - Gate pass dashboard
- `/warden/gate-pass-details/<id>` - Gate pass details
- `/warden/fee-management` - Manage fees
- `/warden/crowd-analytics` - Crowd analytics
- `/warden/post-notice` - Post notice

### Parent Routes
- `/parent-login` - Parent login
- `/parent-register` - Parent registration
- `/parent/dashboard` - Parent dashboard
- `/parent/activity` - View child's activity
- `/parent/complaints` - View complaints
- `/parent/maintenance-updates` - View maintenance alerts
- `/parent/fee-status` - View child's fees
- `/parent/leave-approval/<id>` - Approve leave

### Watchman Routes
- `/watchman/scan-qr` - Scan gate pass QR code

## 🛠️ Technologies Used

- **Backend:** Python Flask
- **Database:** SQLite
- **Frontend:** HTML, CSS, JavaScript
- **QR Code:** qrcode library with PIL
- **Password Hashing:** Werkzeug
- **Session Management:** Flask sessions

## 📝 Documentation

- **SYSTEM_GUIDE.md** - Complete user guide with all features
- **NEW_FEATURES.md** - Summary of advanced features
- **CROWD_MONITORING_GUIDE.md** - Detailed crowd monitoring documentation

## 🎓 Example Workflows

### Student Leave Request
1. Student logs in
2. Clicks "Leave Request"
3. Fills in reason and dates
4. Submits request
5. Parent receives notification
6. Parent approves/rejects
7. Admin reviews and approves/rejects
8. QR code generated for approved leaves
9. Student downloads/displays QR code
10. Presents at gate for verification

### Crowd Monitoring
1. Student logs in
2. Views dashboard with current crowd levels
3. Sees peak usage times
4. Reads smart suggestions
5. Decides best time to visit facility
6. Checks in when visiting

### PG Search
1. Student logs in
2. Opens PG Finder
3. Filters by budget (e.g., 5000-10000)
4. Filters by room type (e.g., Single)
5. Views results with ratings
6. Clicks on PG for details
7. Contacts PG owner

## 🚀 Future Enhancements

- Email notifications for leave approvals
- SMS alerts for unusual crowd situations
- Mobile app for QR scanning
- Advanced analytics and reporting
- Integration with hostel payment systems
- Automated maintenance scheduling
- Student feedback system
- Hostel facility booking system

## 📞 Support

For issues or questions, please refer to the documentation files:
- SYSTEM_GUIDE.md
- NEW_FEATURES.md
- CROWD_MONITORING_GUIDE.md

## 📄 License

This project is provided as-is for hostel management purposes.

## 👥 Contributors

Smart Hostel Management System Development Team

---

**Version:** 1.0.0  
**Last Updated:** March 2026  
**Status:** Production Ready
