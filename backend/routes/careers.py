from flask import Blueprint, request, jsonify
from database import get_db_connection

careers_bp = Blueprint('careers', __name__)

@careers_bp.route('/api/careers/apply', methods=['POST'])
@careers_bp.route('/api/jobs/apply', methods=['POST'])
def apply_job():
    data = request.get_json() or {}

    name = data.get('name', '').strip()
    email = data.get('email', '').strip()
    phone = data.get('phone', '').strip()
    experience_level = data.get('experience_level', 'Fresher').strip()
    technologies = data.get('technologies', [])
    if isinstance(technologies, list):
        technologies_str = ", ".join(technologies)
    else:
        technologies_str = str(technologies).strip()

    resume_url = data.get('resume_url', '').strip()
    portfolio_url = data.get('portfolio_url', '').strip()
    message = data.get('message', '').strip()

    if not name or not email or not phone:
        return jsonify({
            'success': False,
            'message': 'Please provide your Full Name, Email Address, and Phone Number.'
        }), 400

    if not resume_url:
        return jsonify({
            'success': False,
            'message': 'Please upload your Resume / CV to submit a job application.'
        }), 400

    if not technologies_str:
        return jsonify({
            'success': False,
            'message': 'Please select at least one technology or domain.'
        }), 400

    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        if db_type == "mysql":
            sql = """
            INSERT INTO job_applications 
            (application_no, name, email, phone, experience_level, technologies, resume_url, portfolio_url, message, status) 
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            cursor.execute(sql, ("PENDING", name, email, phone, experience_level, technologies_str, resume_url, portfolio_url, message, 'Under Review'))
            new_id = cursor.lastrowid
            app_no = f"WINGROO-JOB-{new_id:04d}"
            cursor.execute("UPDATE job_applications SET application_no = %s WHERE id = %s", (app_no, new_id))
        else:
            sql = """
            INSERT INTO job_applications 
            (application_no, name, email, phone, experience_level, technologies, resume_url, portfolio_url, message, status) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            cursor.execute(sql, ("PENDING", name, email, phone, experience_level, technologies_str, resume_url, portfolio_url, message, 'Under Review'))
            new_id = cursor.lastrowid
            app_no = f"WINGROO-JOB-{new_id:04d}"
            cursor.execute("UPDATE job_applications SET application_no = ? WHERE id = ?", (app_no, new_id))

        conn.commit()

        # Asynchronously sync job application to Google Spreadsheet
        try:
            from services.google_sheets import sync_to_google_sheet
            sync_to_google_sheet('Job Application', {
                'id': new_id,
                'application_no': app_no,
                'name': name,
                'email': email,
                'phone': phone,
                'experience_level': experience_level,
                'technologies': technologies_str,
                'resume_url': resume_url,
                'portfolio_url': portfolio_url,
                'message': message,
                'status': 'Under Review'
            })
        except Exception as sheet_err:
            print(f"[Google Sheet Hook Notice] {sheet_err}")

        return jsonify({
            'success': True,
            'message': 'Your job application has been submitted successfully! Our talent acquisition team will review your profile.',
            'application_no': app_no,
            'application_id': new_id
        }), 201
    except Exception as e:
        print(f"[Error saving job application] {e}")
        return jsonify({
            'success': False,
            'message': f'Failed to submit job application: {str(e)}'
        }), 500
    finally:
        conn.close()

@careers_bp.route('/api/careers/applications', methods=['GET'])
def list_job_applications():
    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM job_applications ORDER BY id DESC")
        rows = cursor.fetchall()
        apps = [dict(r) for r in rows] if rows else []
        return jsonify({'success': True, 'applications': apps, 'total': len(apps)})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e), 'applications': []}), 500
    finally:
        conn.close()


def _serialize_job(row):
    item = dict(row)
    title_val = (item.get('title') or '').strip()
    dept_val = (item.get('department') or '').strip()
    if 'indra institute' in dept_val.lower() or dept_val.lower() == 'iie':
        if 'digital marketing' in title_val.lower():
            item['department'] = 'Digital Marketing'
        elif 'video editor' in title_val.lower():
            item['department'] = 'Media & Content'
        else:
            item['department'] = 'Marketing & Media'
    if item.get('highlight'):
        item['highlight'] = item['highlight'].replace(' · IIE', '').replace('· IIE', '').strip()
    if item.get('description'):
        item['description'] = item['description'].replace('IIE courses', 'our courses')

    raw_skills = item.get('skills') or ''
    if isinstance(raw_skills, list):
        skills_list = [str(s).strip() for s in raw_skills if str(s).strip()]
    else:
        skills_list = [s.strip() for s in str(raw_skills).split(',') if s.strip()]
    item['skills'] = skills_list
    item['skills_text'] = ', '.join(skills_list)
    item['type'] = item.get('job_type') or 'Full-Time'
    if item.get('created_at') is not None:
        item['created_at'] = str(item['created_at'])
    return item


@careers_bp.route('/api/careers/jobs', methods=['GET'])
def list_job_postings():
    include_inactive = request.args.get('include_inactive') in ('1', 'true', 'yes')
    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        if include_inactive:
            cursor.execute("SELECT * FROM job_postings ORDER BY id DESC")
        else:
            cursor.execute("SELECT * FROM job_postings WHERE status = 'Active' ORDER BY id DESC")
        rows = cursor.fetchall()
        jobs = []
        seen = set()
        for r in (rows or []):
            item = _serialize_job(r)
            dedup_key = (
                (item.get('title') or '').strip().lower(),
                (item.get('department') or '').strip().lower(),
            )
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            jobs.append(item)
        return jsonify({'success': True, 'jobs': jobs, 'total': len(jobs)})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e), 'jobs': []}), 500
    finally:
        conn.close()


@careers_bp.route('/api/careers/jobs', methods=['POST'])
def create_job_posting():
    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    department = (data.get('department') or 'Engineering & Innovation').strip()
    location = (data.get('location') or 'Coimbatore / Hybrid').strip()
    job_type = (data.get('job_type') or data.get('type') or 'Full-Time').strip()
    experience = (data.get('experience') or '0 – 2 Years / Freshers Welcome').strip()
    highlight = (data.get('highlight') or 'Join Wingroo Tech Team').strip()
    skills_raw = data.get('skills') or ''
    if isinstance(skills_raw, list):
        skills_str = ', '.join(str(s).strip() for s in skills_raw if str(s).strip())
    else:
        skills_str = str(skills_raw).strip()
    description = (data.get('description') or '').strip()
    status = (data.get('status') or 'Active').strip() or 'Active'

    if not title or not description:
        return jsonify({
            'success': False,
            'message': 'Job Title and Description are required.'
        }), 400

    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        ph = '%s' if db_type == 'mysql' else '?'
        cursor.execute(
            f"SELECT id FROM job_postings WHERE LOWER(TRIM(title)) = LOWER(TRIM({ph})) AND LOWER(TRIM(department)) = LOWER(TRIM({ph})) LIMIT 1",
            (title, department),
        )
        if cursor.fetchone():
            return jsonify({
                'success': False,
                'message': 'A job posting with this title and department already exists.'
            }), 409
        sql = f"""
        INSERT INTO job_postings
        (title, department, location, job_type, experience, highlight, skills, description, status)
        VALUES ({', '.join([ph] * 9)})
        """
        cursor.execute(sql, (title, department, location, job_type, experience, highlight, skills_str, description, status))
        new_id = cursor.lastrowid
        conn.commit()
        cursor.execute(f"SELECT * FROM job_postings WHERE id = {ph}", (new_id,))
        row = cursor.fetchone()
        return jsonify({
            'success': True,
            'message': 'Job posting published successfully to Careers!',
            'job': _serialize_job(row) if row else {'id': new_id, 'title': title}
        }), 201
    except Exception as e:
        return jsonify({'success': False, 'message': f'Failed to create job posting: {str(e)}'}), 500
    finally:
        conn.close()


@careers_bp.route('/api/careers/jobs/<int:job_id>', methods=['PUT', 'PATCH'])
def update_job_posting(job_id):
    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    department = (data.get('department') or 'Engineering & Innovation').strip()
    location = (data.get('location') or 'Coimbatore / Hybrid').strip()
    job_type = (data.get('job_type') or data.get('type') or 'Full-Time').strip()
    experience = (data.get('experience') or '0 – 2 Years / Freshers Welcome').strip()
    highlight = (data.get('highlight') or '').strip()
    skills_raw = data.get('skills') or ''
    if isinstance(skills_raw, list):
        skills_str = ', '.join(str(s).strip() for s in skills_raw if str(s).strip())
    else:
        skills_str = str(skills_raw).strip()
    description = (data.get('description') or '').strip()
    status = (data.get('status') or 'Active').strip() or 'Active'

    if not title or not description:
        return jsonify({
            'success': False,
            'message': 'Job Title and Description are required.'
        }), 400

    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        ph = '%s' if db_type == 'mysql' else '?'
        cursor.execute(f"SELECT id FROM job_postings WHERE id = {ph}", (job_id,))
        if not cursor.fetchone():
            return jsonify({'success': False, 'message': 'Job posting not found.'}), 404

        sql = f"""
        UPDATE job_postings
        SET title = {ph}, department = {ph}, location = {ph}, job_type = {ph},
            experience = {ph}, highlight = {ph}, skills = {ph}, description = {ph}, status = {ph}
        WHERE id = {ph}
        """
        cursor.execute(sql, (title, department, location, job_type, experience, highlight, skills_str, description, status, job_id))
        conn.commit()
        cursor.execute(f"SELECT * FROM job_postings WHERE id = {ph}", (job_id,))
        row = cursor.fetchone()
        return jsonify({
            'success': True,
            'message': 'Job posting updated successfully!',
            'job': _serialize_job(row) if row else {'id': job_id, 'title': title}
        })
    except Exception as e:
        return jsonify({'success': False, 'message': f'Failed to update job posting: {str(e)}'}), 500
    finally:
        conn.close()


@careers_bp.route('/api/careers/jobs/<int:job_id>', methods=['DELETE'])
def delete_job_posting(job_id):
    conn, db_type = get_db_connection()
    try:
        cursor = conn.cursor()
        ph = '%s' if db_type == 'mysql' else '?'
        cursor.execute(f"DELETE FROM job_postings WHERE id = {ph}", (job_id,))
        conn.commit()
        return jsonify({'success': True, 'message': 'Job posting deleted successfully.'})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Failed to delete job posting: {str(e)}'}), 500
    finally:
        conn.close()
