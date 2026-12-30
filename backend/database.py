import pymysql
import sqlite3
import os
from config import Config

def get_db_connection():
    """
    Connect to the dedicated standalone MySQL database: 'wingrootech_db'.
    Falls back to SQLite if MySQL is unreachable.
    """
    try:
        if os.getenv("DATABASE_URL", "").startswith("sqlite"):
            raise Exception("Using SQLite configured in DATABASE_URL")
        connection = pymysql.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            database=Config.MYSQL_DB,
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=3
        )
        return connection, "mysql"
    except Exception as e:
        if not os.getenv("DATABASE_URL", "").startswith("sqlite"):
            print(f"[Database Warning] MySQL connection to '{Config.MYSQL_DB}' failed ({e}). Using local SQLite fallback.")
        db_path = os.path.join(os.path.dirname(__file__), "fallback_wingrootech.db")
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        init_sqlite_tables(conn)
        return conn, "sqlite"

def init_mysql_tables_if_needed():
    """Ensure 'wingrootech_db' and all required tables exist in MySQL (AWS RDS / Local)"""
    if os.getenv("DATABASE_URL", "").startswith("sqlite") or os.getenv("GITHUB_ACTIONS"):
        return
    try:
        conn = pymysql.connect(
            host=Config.MYSQL_HOST,
            port=Config.MYSQL_PORT,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            connect_timeout=3
        )
        with conn.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.MYSQL_DB}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
            cursor.execute(f"USE `{Config.MYSQL_DB}`;")
            
            # 1. Contacts Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL,
                phone VARCHAR(30),
                subject VARCHAR(100) DEFAULT 'General Inquiry',
                message TEXT NOT NULL,
                status VARCHAR(50) DEFAULT 'Under Review',
                notes TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            try:
                cursor.execute("ALTER TABLE contacts ADD COLUMN status VARCHAR(50) DEFAULT 'Under Review';")
            except Exception:
                pass
            try:
                cursor.execute("ALTER TABLE contacts ADD COLUMN notes TEXT DEFAULT NULL;")
            except Exception:
                pass
            
            # 2. Internship Applications Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS internship_applications (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL,
                phone VARCHAR(30) NOT NULL,
                college VARCHAR(150) NOT NULL,
                course VARCHAR(100) NOT NULL,
                year VARCHAR(50) NOT NULL,
                internship_type VARCHAR(100) NOT NULL,
                technology VARCHAR(100) NOT NULL,
                message TEXT,
                resume_url VARCHAR(255) DEFAULT NULL,
                status VARCHAR(50) DEFAULT 'Under Review',
                application_no VARCHAR(50) DEFAULT NULL,
                notes TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            for col_sql in [
                "ALTER TABLE internship_applications ADD COLUMN resume_url VARCHAR(255) DEFAULT NULL",
                "ALTER TABLE internship_applications ADD COLUMN status VARCHAR(50) DEFAULT 'Under Review'",
                "ALTER TABLE internship_applications ADD COLUMN application_no VARCHAR(50) DEFAULT NULL",
                "ALTER TABLE internship_applications ADD COLUMN notes TEXT DEFAULT NULL",
            ]:
                try:
                    cursor.execute(col_sql)
                except Exception:
                    pass
            
            # 3. Projects Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(100) NOT NULL,
                heading VARCHAR(255),
                tag VARCHAR(100) DEFAULT 'Featured Project',
                tags TEXT,
                description TEXT,
                category VARCHAR(100) NOT NULL,
                theme_color VARCHAR(50) DEFAULT '#4f46e5',
                image VARCHAR(255),
                video_url VARCHAR(255),
                media_type VARCHAR(50) DEFAULT 'image',
                project_url VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            for col_sql in [
                "ALTER TABLE projects ADD COLUMN description TEXT",
                "ALTER TABLE projects ADD COLUMN video_url VARCHAR(255)",
                "ALTER TABLE projects ADD COLUMN media_type VARCHAR(50) DEFAULT 'image'"
            ]:
                try:
                    cursor.execute(col_sql)
                except Exception:
                    pass
            
            # 4. Events Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(100) NOT NULL,
                tagline VARCHAR(255),
                badge VARCHAR(100) DEFAULT 'Interactive',
                description TEXT NOT NULL,
                event_date VARCHAR(100) NOT NULL,
                location VARCHAR(150) NOT NULL,
                image VARCHAR(255),
                poster_url VARCHAR(255),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # 5. Event Registrations Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS event_registrations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                registration_no VARCHAR(50) NOT NULL,
                event_id INT DEFAULT NULL,
                event_title VARCHAR(150) NOT NULL,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL,
                phone VARCHAR(30) NOT NULL,
                college VARCHAR(150) NOT NULL,
                year VARCHAR(50) DEFAULT NULL,
                status VARCHAR(50) DEFAULT 'Confirmed',
                notes TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # 6. Job Applications Table (Careers / Join Our Team)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS job_applications (
                id INT AUTO_INCREMENT PRIMARY KEY,
                application_no VARCHAR(50) NOT NULL,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100) NOT NULL,
                phone VARCHAR(30) NOT NULL,
                experience_level VARCHAR(50) DEFAULT 'Fresher',
                technologies TEXT NOT NULL,
                resume_url VARCHAR(255) DEFAULT NULL,
                portfolio_url VARCHAR(255) DEFAULT NULL,
                message TEXT,
                status VARCHAR(50) DEFAULT 'Under Review',
                notes TEXT DEFAULT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # Seed Projects (All 5 Featured & Candidates' Projects)
            cursor.execute("SELECT COUNT(*) FROM projects")
            if cursor.fetchone()[0] == 0:
                cursor.execute("""
                INSERT INTO projects (title, heading, tag, tags, description, category, theme_color, project_url, image, video_url, media_type) VALUES 
                ('ZENTIME', 'Modern and user-focused digital solution.', 'Featured Project', 'React, Node.js, Web Platform', 'Zentime is one of the projects developed by Wingroo Technologies, showcasing our approach toward building modern and user-focused digital solutions. The project focuses on combining functionality with a clean and intuitive experience, demonstrating how technology can be structured around the needs of its users.', 'Web Application', '#4f46e5', 'https://wingrootechnologies.com/', '/zentime-preview.jpg', '', 'image'),
                ('IIE PLUS', 'Educational & career advancement ecosystem.', 'Featured Project', 'React, Flask, MySQL, Cloud', 'IIE Plus is another project associated with Wingroo Technologies, demonstrating our focus on developing digital platforms that bring information, users and opportunities together. The project represents our approach to creating technology that is accessible, practical and designed around a clear purpose.', 'Digital Platform', '#06b6d4', 'https://wingrootechnologies.com/', '/iie-plus-preview.jpg', '', 'image'),
                ('TOURISTS GUARD', 'Intelligent Tourist Safety & Travel Assistance Platform.', "Our Candidates' Work", 'Real-time GPS SOS, Safety Heatmaps, Multi-lingual Guide, Verified Hotspots, Cloud Alerts', 'Tourists Guard is a smart travel security and assistance platform developed by Wingroo Technologies. It provides real-time emergency alerts, geofenced tourist zone guidance, verified local services, multi-lingual SOS assistance, and live safety monitoring to ensure secure travel experiences worldwide.', 'Web & Mobile App', '#f59e0b', '', '/tourists-guard-preview.jpg', '', 'image'),
                ('SMART AI BOT', 'Next-Gen Conversational AI & Automated Enterprise Assistant.', "Our Candidates' Work", 'Conversational AI, Natural Language Processing, 24/7 Automation, Multi-Channel, Workflow Integration', 'Smart AI Bot is an intelligent conversational agent engineered by Wingroo Technologies. Built with advanced NLP and real-time knowledge retrieval, it automates multi-channel customer inquiries, streamlines internal enterprise workflows, and delivers personalized, context-aware user interactions 24/7.', 'AI Platform', '#8b5cf6', '', '/smart-ai-bot-preview.jpg', '', 'image'),
                ('VIRTUEHIRE', 'AI-Powered Talent Acquisition & Recruitment Pipeline.', "Our Candidates' Work", 'AI Candidate Screening, Resume Parsing, Automated Interviews, Talent Analytics, HR Pipeline', 'VirtueHire is an intelligent hiring and talent assessment platform developed by Wingroo Technologies. It transforms the recruitment lifecycle with AI-driven resume parsing, automated candidate screening, interactive interview scheduling, and skill-matching analytics to help organizations hire top talent efficiently.', 'HR Tech / SaaS', '#10b981', '', '/virtuehire-preview.jpg', '', 'image')
                """)

            # Seed Events
            cursor.execute("SELECT COUNT(*) FROM events")
            if cursor.fetchone()[0] == 0:
                cursor.execute("""
                INSERT INTO events (title, description, event_date, location) VALUES
                ('Tech Talks', 'Interactive sessions covering emerging technologies, development trends, career opportunities and insights from the technology industry.', 'Monthly Series', 'Wingroo Innovation Hub & Online'),
                ('Technical Workshops', 'Hands-on learning sessions where participants can explore technologies, work with tools and understand concepts by actually applying them.', 'Bi-Weekly', 'Hybrid Mode (Coimbatore / Virtual)'),
                ('Hackathons', 'Collaborative challenges that encourage participants to turn ideas into working solutions while solving practical problems.', 'Quarterly Event', 'Partner University Campuses'),
                ('Career & Industry Sessions', 'Sessions designed to help students understand industry expectations, career paths, technical skills and the transition from student life to professional life.', 'Upcoming Session', 'Live Webinar & Campus Audits')
                """)

            # 7. College Internship Postings Table (Created by Admin)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS college_internships (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(150) NOT NULL,
                domain VARCHAR(100) NOT NULL,
                internship_type VARCHAR(100) DEFAULT 'College Internship',
                duration VARCHAR(100) DEFAULT '15 – 20 Days',
                badge VARCHAR(100) DEFAULT 'Enrolling Now',
                mode VARCHAR(100) DEFAULT 'Hybrid (Coimbatore / Virtual)',
                stipend_or_scholarship VARCHAR(150) DEFAULT 'Up to 100% Fee Waiver',
                poster_url VARCHAR(255) DEFAULT '',
                description TEXT NOT NULL,
                highlights TEXT,
                schedule_info VARCHAR(255) DEFAULT 'Mon – Fri (09:30 AM – 04:30 PM)',
                status VARCHAR(50) DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # 8. Website Showcase Gallery Photos Table (Uploaded by Admin)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS gallery_photos (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(150) DEFAULT '',
                caption VARCHAR(255) DEFAULT '',
                image_url VARCHAR(500) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # 9. Job Postings Table (Created by Admin -> Shown in Careers)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS job_postings (
                id INT AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(150) NOT NULL,
                department VARCHAR(120) DEFAULT 'Engineering & Innovation',
                location VARCHAR(120) DEFAULT 'Coimbatore / Hybrid',
                job_type VARCHAR(80) DEFAULT 'Full-Time',
                experience VARCHAR(120) DEFAULT '0 – 2 Years / Freshers Welcome',
                highlight VARCHAR(180) DEFAULT '',
                skills TEXT,
                description TEXT NOT NULL,
                status VARCHAR(50) DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)

            # Clean up any duplicate job_postings created by concurrent workers & lock during seed
            try:
                cursor.execute("SELECT GET_LOCK('wingroo_job_postings_seed', 10)")
                cursor.execute("SELECT COUNT(*) FROM job_postings")
                if cursor.fetchone()[0] == 0:
                    cursor.execute("""
                    INSERT INTO job_postings
                    (title, department, location, job_type, experience, highlight, skills, description, status)
                    VALUES
                    ('Full-Stack AI Engineer', 'Engineering & Innovation', 'Coimbatore / Hybrid', 'Full-Time', '0 – 2 Years / Freshers Welcome', 'Work on live 72h MVPs & Agentic AI', 'React, Python, FastAPI, Cursor, Claude API, Tailwind/CSS', 'Build robust web applications and autonomous AI pipelines using React, Python, and cutting-edge Vibe Coding tools.', 'Active'),
                    ('Agentic AI & Prompt Engineer', 'Artificial Intelligence', 'Coimbatore / Remote', 'Full-Time', 'Fresher / 1 – 3 Years', 'Pioneer next-gen Autonomous Workflows', 'Python, LangChain, OpenAI/Claude API, Autonomous Agents, Prompt Architecture', 'Design autonomous multi-agent systems for Gmail auto-replies, CRM workflows, and multi-modal prompt pipelines.', 'Active'),
                    ('Mobile App Developer (Flutter / React Native)', 'Mobile Solutions', 'Coimbatore', 'Full-Time', '1 – 3 Years', 'Build ZENTIME & IIE PULSE web & mobile apps', 'Flutter, Dart, React Native, React.js, REST APIs, Firebase, State Management', 'Lead web and mobile app development for flagship products including ZENTIME and IIE PULSE (Web & Mobile Platform) with offline sync and clean state management.', 'Active'),
                    ('Frontend Developer & UI/UX Specialist', 'Product & Design', 'Coimbatore', 'Full-Time', '0 – 2 Years / Freshers Welcome', 'Create state-of-the-art Web & App UIs', 'Figma, React, Modern Vanilla CSS, Responsive UI, Interaction Design', 'Craft visually stunning, high-converting interfaces, micro-animations, and reusable component libraries.', 'Active'),
                    ('Digital Marketing Trainee / Junior Executive', 'Digital Marketing', 'Coimbatore', 'Full-Time', 'Fresher / 0–1 Year', 'Rs. 10,000 - 15,000 / month', 'Social Media Marketing, Meta Ads, Google Ads, Canva, SEO, ChatGPT, Lead Generation', 'Job Objective:\nWe are looking for an enthusiastic and creative beginner who is interested in digital marketing, social media, online advertising, and lead generation. The candidate will work with our marketing team to promote IT training programs, internships, workshops, and career-oriented courses.\n\nKey Responsibilities:\nSocial Media Marketing:\n- Manage Instagram, Facebook and LinkedIn pages.\n- Schedule posts, stories, reels and promotional content.\n- Assist in creating social media content and marketing campaigns.\n- Maintain a monthly content calendar.\n\nDigital Advertising:\n- Learn and assist in running Meta Ads (Facebook & Instagram).\n- Support Google Ads campaign execution.\n- Monitor advertising performance, reach, impressions and leads.\n- Assist in improving campaign results and lead quality.\n\nContent & Creative Marketing:\n- Create basic promotional designs using Canva.\n- Prepare captions, hashtags and promotional messages.\n- Coordinate with the design team for posters and videos.\n- Use AI tools like ChatGPT for content ideas and marketing productivity.\n\nSEO & Online Presence:\n- Assist with keyword research and SEO activities.\n- Update Google Business Profiles.\n- Support website content optimization.\n- Improve online visibility for our courses and services.\n\nLead Generation & Reporting:\n- Support digital enquiry generation campaigns.\n- Maintain campaign reports and lead tracking sheets.\n- Coordinate with the counselling team regarding marketing leads.\n- Analyze basic marketing metrics and campaign performance.\n\nRequired Skills:\n- Basic computer and internet knowledge.\n- Interest in social media and digital marketing.\n- Basic English communication and writing skills.\n- Creative thinking and willingness to learn.\n- Basic Canva knowledge is an advantage.\n- Knowledge of ChatGPT and AI tools is an advantage.\n\nCandidate Expectations:\n- Willingness to learn digital marketing from the basics.\n- Ability to work in a team and follow deadlines.\n- Creative and proactive approach.\n- Interest in developing practical marketing skills.\n\nSalary: Rs. 10,000 - 15,000 per month (based on skills and performance).\nCareer Opportunity: Hands-on training in digital marketing, advertising, SEO, AI-powered marketing and lead generation.', 'Active'),
                    ('Video Editor & Content Creator (Reels / Shorts)', 'Media & Content', 'Coimbatore', 'Full-Time', 'Fresher / 0–1 Year', 'Rs. 10,000 - 15,000 / month', 'CapCut, Premiere Pro, DaVinci Resolve, Reels & Shorts, Photography, Videography, Canva', 'Job Objective:\nWe are looking for a creative and energetic beginner who is passionate about video editing, photography, reels creation, and digital content production. The candidate will create engaging visual content to promote our IT courses, internships, workshops, student testimonials, and institutional branding.\n\nKey Responsibilities:\n1. Video Editing & Reels Creation:\n- Edit Instagram Reels, YouTube Shorts and promotional videos.\n- Create engaging short-form videos with transitions, subtitles, effects and background music.\n- Edit student testimonials, trainer videos, workshop highlights and educational content.\n- Create engaging hooks and storytelling formats to improve audience retention.\n- Adapt videos for Instagram, YouTube, Facebook and LinkedIn.\n\n2. Photography & Videography:\n- Capture photos and videos of students, trainers, classrooms and institute activities.\n- Shoot professional promotional videos, student reviews and campus highlights.\n- Record interviews, workshops, seminars and internship activities.\n- Handle basic lighting, camera framing, audio recording and composition.\n\n3. Content Creation & Branding:\n- Develop creative video concepts for course promotions and admission campaigns.\n- Create human-touch, corporate-style content for education and career branding.\n- Coordinate with the digital marketing team for campaign requirements.\n- Maintain consistent branding and visual quality across platforms.\n\n4. Social Media Content Support:\n- Prepare content for Instagram Reels, YouTube Shorts and Facebook videos.\n- Assist in planning weekly video content calendars.\n- Support lead-generation campaigns through promotional video creatives.\n- Identify trending video formats and apply them appropriately to educational content.\n\nRequired Skills:\n- Basic knowledge of video editing software such as CapCut, Premiere Pro or DaVinci Resolve.\n- Basic photography and videography skills.\n- Creativity in reels, shorts and storytelling.\n- Knowledge of camera framing, lighting and audio recording.\n- Basic Canva and AI video tools knowledge is an advantage.\n- Willingness to learn and experiment with new content formats.\n\nCandidate Profile:\n- Fresher or beginner with a strong interest in video production.\n- Creative, energetic and self-motivated.\n- Comfortable capturing videos of students, trainers and events.\n- Willing to work on-site and support institute activities.\n- Portfolio or sample reels preferred, even if created using a mobile phone.\n\nSalary: Rs. 10,000 - 15,000 per month, based on skills and practical ability.\nCareer Opportunity: Hands-on experience in corporate video production, educational branding, social media content creation, and digital marketing campaigns.', 'Active')
                    """)
                cursor.execute("""
                    UPDATE job_postings
                    SET department = CASE
                            WHEN title LIKE '%Digital Marketing%' THEN 'Digital Marketing'
                            WHEN title LIKE '%Video Editor%' THEN 'Media & Content'
                            ELSE department
                        END,
                        highlight = REPLACE(highlight, ' · IIE', ''),
                        description = REPLACE(description, 'IIE courses', 'our courses')
                    WHERE department LIKE '%IIE%' OR highlight LIKE '%IIE%' OR description LIKE '%IIE courses%'
                """)
                cursor.execute("""
                    DELETE jp1 FROM job_postings jp1
                    INNER JOIN job_postings jp2
                    WHERE jp1.id > jp2.id
                      AND LOWER(TRIM(jp1.title)) = LOWER(TRIM(jp2.title))
                      AND LOWER(TRIM(jp1.department)) = LOWER(TRIM(jp2.department))
                """)
            finally:
                try:
                    cursor.execute("SELECT RELEASE_LOCK('wingroo_job_postings_seed')")
                except Exception:
                    pass

            # Seed College Internships if empty
            cursor.execute("SELECT COUNT(*) FROM college_internships")
            if cursor.fetchone()[0] == 0:
                cursor.execute("""
                INSERT INTO college_internships 
                (title, domain, internship_type, duration, badge, mode, stipend_or_scholarship, poster_url, description, highlights, schedule_info, status) 
                VALUES 
                ('Full Stack Web & Cloud Cohort (15–20 Days)', 'Full Stack Development', 'College Internship', '15 – 20 Days', 'Up to 100% Scholarship', 'Hybrid (Coimbatore / Virtual)', 'Up to 100% Fee Waiver', '/images/wingroo-internship-team.jpg', 'Master client-server architecture, modern React UI, RESTful backends, database models, and production cloud deployment with daily hands-on industry labs.', 'React 19 Component Architecture, RESTful Flask/Express APIs, MySQL Relational Database, Cloud Deployment on Render/Vercel, Verified Certificate & GitHub Proof', 'Mon – Fri (09:30 AM – 04:30 PM)', 'Active'),
                ('Applied AI & Machine Learning Fellowship', 'AI & Machine Learning', 'College Internship', '15 – 20 Days', 'Fast-Track Cohort', 'Hybrid (Coimbatore / Virtual)', 'Merit Grants + Capstone Project', '/smart-ai-bot-preview.jpg', 'Hands-on data preprocessing, exploratory analysis, supervised & unsupervised machine learning models, neural networks, and live API deployment.', 'NumPy & Pandas Data Wrangling, Scikit-Learn Classifiers & Regression, Deep Learning Intro, REST API Model Serving, Capstone Defense & Viva', 'Mon – Fri (09:30 AM – 04:30 PM)', 'Active'),
                ('Python Backend & Automation Systems', 'Python Development', 'College Internship', '15 – 20 Days', 'Enrolling Now', 'Hybrid (Coimbatore / Virtual)', 'Up to 100% Fee Waiver', '/tourists-guard-preview.jpg', 'Designed for backend engineering, REST microservices, database ORMs, automation tools, and production API architectures with Python.', 'Advanced Python 3 OOP, Flask Application Blueprints, Relational DB with MySQL, JWT Authentication & Security, WSGI & Production Tuning', 'Mon – Fri (09:30 AM – 04:30 PM)', 'Active')
                """)

            conn.commit()
            print(f"[Database] Standalone project database '{Config.MYSQL_DB}' initialized successfully.")
        conn.close()
    except Exception as e:
        print(f"[Database Notice] MySQL setup skipped: {e}")

def init_sqlite_tables(conn):
    """Fallback local SQLite table provisioning"""
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT,
        subject TEXT,
        message TEXT NOT NULL,
        status TEXT DEFAULT 'Under Review',
        notes TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    try:
        cursor.execute("ALTER TABLE contacts ADD COLUMN status TEXT DEFAULT 'Under Review';")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE contacts ADD COLUMN notes TEXT;")
    except Exception:
        pass
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS internship_applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        college TEXT NOT NULL,
        course TEXT NOT NULL,
        year TEXT NOT NULL,
        internship_type TEXT NOT NULL,
        technology TEXT NOT NULL,
        message TEXT,
        resume_url TEXT DEFAULT NULL,
        status TEXT DEFAULT 'Under Review',
        application_no TEXT DEFAULT NULL,
        notes TEXT DEFAULT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    for col_sql in [
        "ALTER TABLE internship_applications ADD COLUMN resume_url TEXT DEFAULT NULL",
        "ALTER TABLE internship_applications ADD COLUMN status TEXT DEFAULT 'Under Review'",
        "ALTER TABLE internship_applications ADD COLUMN application_no TEXT DEFAULT NULL",
        "ALTER TABLE internship_applications ADD COLUMN notes TEXT DEFAULT NULL",
    ]:
        try:
            cursor.execute(col_sql)
        except Exception:
            pass
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        heading TEXT,
        tag TEXT DEFAULT 'Featured Project',
        tags TEXT,
        description TEXT,
        category TEXT NOT NULL,
        theme_color TEXT DEFAULT '#4f46e5',
        image TEXT,
        video_url TEXT,
        media_type TEXT DEFAULT 'image',
        project_url TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    for col_sql in [
        "ALTER TABLE projects ADD COLUMN heading TEXT",
        "ALTER TABLE projects ADD COLUMN tag TEXT DEFAULT 'Featured Project'",
        "ALTER TABLE projects ADD COLUMN tags TEXT",
        "ALTER TABLE projects ADD COLUMN theme_color TEXT DEFAULT '#4f46e5'",
        "ALTER TABLE projects ADD COLUMN video_url TEXT",
        "ALTER TABLE projects ADD COLUMN media_type TEXT DEFAULT 'image'"
    ]:
        try:
            cursor.execute(col_sql)
        except Exception:
            pass

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        tagline TEXT,
        badge TEXT DEFAULT 'Interactive',
        description TEXT NOT NULL,
        event_date TEXT NOT NULL,
        location TEXT NOT NULL,
        image TEXT,
        poster_url TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    for col_sql in [
        "ALTER TABLE events ADD COLUMN tagline TEXT",
        "ALTER TABLE events ADD COLUMN badge TEXT DEFAULT 'Interactive'"
    ]:
        try:
            cursor.execute(col_sql)
        except Exception:
            pass
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS event_registrations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        registration_no TEXT NOT NULL,
        event_id INTEGER,
        event_title TEXT NOT NULL,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        college TEXT NOT NULL,
        year TEXT,
        status TEXT DEFAULT 'Confirmed',
        notes TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS job_applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        application_no TEXT NOT NULL,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        experience_level TEXT DEFAULT 'Fresher',
        technologies TEXT NOT NULL,
        resume_url TEXT,
        portfolio_url TEXT,
        message TEXT,
        status TEXT DEFAULT 'Under Review',
        notes TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS college_internships (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        domain TEXT NOT NULL,
        internship_type TEXT DEFAULT 'College Internship',
        duration TEXT DEFAULT '15 – 20 Days',
        badge TEXT DEFAULT 'Enrolling Now',
        mode TEXT DEFAULT 'Hybrid (Coimbatore / Virtual)',
        stipend_or_scholarship TEXT DEFAULT 'Up to 100% Fee Waiver',
        poster_url TEXT DEFAULT '',
        description TEXT NOT NULL,
        highlights TEXT,
        schedule_info TEXT DEFAULT 'Mon – Fri (09:30 AM – 04:30 PM)',
        status TEXT DEFAULT 'Active',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gallery_photos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT DEFAULT '',
        caption TEXT DEFAULT '',
        image_url TEXT NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS job_postings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        department TEXT DEFAULT 'Engineering & Innovation',
        location TEXT DEFAULT 'Coimbatore / Hybrid',
        job_type TEXT DEFAULT 'Full-Time',
        experience TEXT DEFAULT '0 – 2 Years / Freshers Welcome',
        highlight TEXT DEFAULT '',
        skills TEXT,
        description TEXT NOT NULL,
        status TEXT DEFAULT 'Active',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """)

    cursor.execute("SELECT COUNT(*) FROM job_postings")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
        INSERT INTO job_postings
        (title, department, location, job_type, experience, highlight, skills, description, status)
        VALUES
        ('Full-Stack AI Engineer', 'Engineering & Innovation', 'Coimbatore / Hybrid', 'Full-Time', '0 – 2 Years / Freshers Welcome', 'Work on live 72h MVPs & Agentic AI', 'React, Python, FastAPI, Cursor, Claude API, Tailwind/CSS', 'Build robust web applications and autonomous AI pipelines using React, Python, and cutting-edge Vibe Coding tools.', 'Active'),
        ('Agentic AI & Prompt Engineer', 'Artificial Intelligence', 'Coimbatore / Remote', 'Full-Time', 'Fresher / 1 – 3 Years', 'Pioneer next-gen Autonomous Workflows', 'Python, LangChain, OpenAI/Claude API, Autonomous Agents, Prompt Architecture', 'Design autonomous multi-agent systems for Gmail auto-replies, CRM workflows, and multi-modal prompt pipelines.', 'Active'),
        ('Mobile App Developer (Flutter / React Native)', 'Mobile Solutions', 'Coimbatore', 'Full-Time', '1 – 3 Years', 'Build ZENTIME & IIE PULSE web & mobile apps', 'Flutter, Dart, React Native, React.js, REST APIs, Firebase, State Management', 'Lead web and mobile app development for flagship products including ZENTIME and IIE PULSE (Web & Mobile Platform) with offline sync and clean state management.', 'Active'),
        ('Frontend Developer & UI/UX Specialist', 'Product & Design', 'Coimbatore', 'Full-Time', '0 – 2 Years / Freshers Welcome', 'Create state-of-the-art Web & App UIs', 'Figma, React, Modern Vanilla CSS, Responsive UI, Interaction Design', 'Craft visually stunning, high-converting interfaces, micro-animations, and reusable component libraries.', 'Active'),
        ('Digital Marketing Trainee / Junior Executive', 'Digital Marketing', 'Coimbatore', 'Full-Time', 'Fresher / 0–1 Year', 'Rs. 10,000 - 15,000 / month', 'Social Media Marketing, Meta Ads, Google Ads, Canva, SEO, ChatGPT, Lead Generation', 'Job Objective:\nWe are looking for an enthusiastic and creative beginner who is interested in digital marketing, social media, online advertising, and lead generation. The candidate will work with our marketing team to promote IT training programs, internships, workshops, and career-oriented courses.\n\nKey Responsibilities:\nSocial Media Marketing:\n- Manage Instagram, Facebook and LinkedIn pages.\n- Schedule posts, stories, reels and promotional content.\n- Assist in creating social media content and marketing campaigns.\n- Maintain a monthly content calendar.\n\nDigital Advertising:\n- Learn and assist in running Meta Ads (Facebook & Instagram).\n- Support Google Ads campaign execution.\n- Monitor advertising performance, reach, impressions and leads.\n- Assist in improving campaign results and lead quality.\n\nContent & Creative Marketing:\n- Create basic promotional designs using Canva.\n- Prepare captions, hashtags and promotional messages.\n- Coordinate with the design team for posters and videos.\n- Use AI tools like ChatGPT for content ideas and marketing productivity.\n\nSEO & Online Presence:\n- Assist with keyword research and SEO activities.\n- Update Google Business Profiles.\n- Support website content optimization.\n- Improve online visibility for our courses and services.\n\nLead Generation & Reporting:\n- Support digital enquiry generation campaigns.\n- Maintain campaign reports and lead tracking sheets.\n- Coordinate with the counselling team regarding marketing leads.\n- Analyze basic marketing metrics and campaign performance.\n\nRequired Skills:\n- Basic computer and internet knowledge.\n- Interest in social media and digital marketing.\n- Basic English communication and writing skills.\n- Creative thinking and willingness to learn.\n- Basic Canva knowledge is an advantage.\n- Knowledge of ChatGPT and AI tools is an advantage.\n\nCandidate Expectations:\n- Willingness to learn digital marketing from the basics.\n- Ability to work in a team and follow deadlines.\n- Creative and proactive approach.\n- Interest in developing practical marketing skills.\n\nSalary: Rs. 10,000 - 15,000 per month (based on skills and performance).\nCareer Opportunity: Hands-on training in digital marketing, advertising, SEO, AI-powered marketing and lead generation.', 'Active'),
        ('Video Editor & Content Creator (Reels / Shorts)', 'Media & Content', 'Coimbatore', 'Full-Time', 'Fresher / 0–1 Year', 'Rs. 10,000 - 15,000 / month', 'CapCut, Premiere Pro, DaVinci Resolve, Reels & Shorts, Photography, Videography, Canva', 'Job Objective:\nWe are looking for a creative and energetic beginner who is passionate about video editing, photography, reels creation, and digital content production. The candidate will create engaging visual content to promote our IT courses, internships, workshops, student testimonials, and institutional branding.\n\nKey Responsibilities:\n1. Video Editing & Reels Creation:\n- Edit Instagram Reels, YouTube Shorts and promotional videos.\n- Create engaging short-form videos with transitions, subtitles, effects and background music.\n- Edit student testimonials, trainer videos, workshop highlights and educational content.\n- Create engaging hooks and storytelling formats to improve audience retention.\n- Adapt videos for Instagram, YouTube, Facebook and LinkedIn.\n\n2. Photography & Videography:\n- Capture photos and videos of students, trainers, classrooms and institute activities.\n- Shoot professional promotional videos, student reviews and campus highlights.\n- Record interviews, workshops, seminars and internship activities.\n- Handle basic lighting, camera framing, audio recording and composition.\n\n3. Content Creation & Branding:\n- Develop creative video concepts for course promotions and admission campaigns.\n- Create human-touch, corporate-style content for education and career branding.\n- Coordinate with the digital marketing team for campaign requirements.\n- Maintain consistent branding and visual quality across platforms.\n\n4. Social Media Content Support:\n- Prepare content for Instagram Reels, YouTube Shorts and Facebook videos.\n- Assist in planning weekly video content calendars.\n- Support lead-generation campaigns through promotional video creatives.\n- Identify trending video formats and apply them appropriately to educational content.\n\nRequired Skills:\n- Basic knowledge of video editing software such as CapCut, Premiere Pro or DaVinci Resolve.\n- Basic photography and videography skills.\n- Creativity in reels, shorts and storytelling.\n- Knowledge of camera framing, lighting and audio recording.\n- Basic Canva and AI video tools knowledge is an advantage.\n- Willingness to learn and experiment with new content formats.\n\nCandidate Profile:\n- Fresher or beginner with a strong interest in video production.\n- Creative, energetic and self-motivated.\n- Comfortable capturing videos of students, trainers and events.\n- Willing to work on-site and support institute activities.\n- Portfolio or sample reels preferred, even if created using a mobile phone.\n\nSalary: Rs. 10,000 - 15,000 per month, based on skills and practical ability.\nCareer Opportunity: Hands-on experience in corporate video production, educational branding, social media content creation, and digital marketing campaigns.', 'Active')
        """)
    cursor.execute("""
        UPDATE job_postings
        SET department = CASE
                WHEN title LIKE '%Digital Marketing%' THEN 'Digital Marketing'
                WHEN title LIKE '%Video Editor%' THEN 'Media & Content'
                ELSE department
            END,
            highlight = REPLACE(highlight, ' · IIE', ''),
            description = REPLACE(description, 'IIE courses', 'our courses')
        WHERE department LIKE '%IIE%' OR highlight LIKE '%IIE%' OR description LIKE '%IIE courses%'
    """)

    cursor.execute("""
        DELETE FROM job_postings
        WHERE id NOT IN (
            SELECT MIN(id) FROM job_postings
            GROUP BY LOWER(TRIM(title)), LOWER(TRIM(department))
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM college_internships")
    if cursor.fetchone()[0] == 0:
        cursor.execute("""
        INSERT INTO college_internships 
        (title, domain, internship_type, duration, badge, mode, stipend_or_scholarship, poster_url, description, highlights, schedule_info, status) 
        VALUES 
        ('Full Stack Web & Cloud Cohort (15–20 Days)', 'Full Stack Development', 'College Internship', '15 – 20 Days', 'Up to 100% Scholarship', 'Hybrid (Coimbatore / Virtual)', 'Up to 100% Fee Waiver', '/images/wingroo-internship-team.jpg', 'Master client-server architecture, modern React UI, RESTful backends, database models, and production cloud deployment with daily hands-on industry labs.', 'React 19 Component Architecture, RESTful Flask/Express APIs, MySQL Relational Database, Cloud Deployment on Render/Vercel, Verified Certificate & GitHub Proof', 'Mon – Fri (09:30 AM – 04:30 PM)', 'Active'),
        ('Applied AI & Machine Learning Fellowship', 'AI & Machine Learning', 'College Internship', '15 – 20 Days', 'Fast-Track Cohort', 'Hybrid (Coimbatore / Virtual)', 'Merit Grants + Capstone Project', '/smart-ai-bot-preview.jpg', 'Hands-on data preprocessing, exploratory analysis, supervised & unsupervised machine learning models, neural networks, and live API deployment.', 'NumPy & Pandas Data Wrangling, Scikit-Learn Classifiers & Regression, Deep Learning Intro, REST API Model Serving, Capstone Defense & Viva', 'Mon – Fri (09:30 AM – 04:30 PM)', 'Active'),
        ('Python Backend & Automation Systems', 'Python Development', 'College Internship', '15 – 20 Days', 'Enrolling Now', 'Hybrid (Coimbatore / Virtual)', 'Up to 100% Fee Waiver', '/tourists-guard-preview.jpg', 'Designed for backend engineering, REST microservices, database ORMs, automation tools, and production API architectures with Python.', 'Advanced Python 3 OOP, Flask Application Blueprints, Relational DB with MySQL, JWT Authentication & Security, WSGI & Production Tuning', 'Mon – Fri (09:30 AM – 04:30 PM)', 'Active')
        """)

    conn.commit()
