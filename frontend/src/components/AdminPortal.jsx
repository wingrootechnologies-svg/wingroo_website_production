import React, { useState, useEffect } from 'react';
import {
  ShieldCheck,
  X,
  RefreshCw,
  Mail,
  GraduationCap,
  Trash2,
  ExternalLink,
  Search,
  Download,
  Lock,
  CheckCircle,
  PlusCircle,
  FolderGit2,
  CalendarCheck,
  Upload,
  Image as ImageIcon,
  Video,
  Sparkles,
  AlertCircle,
  LogIn,
  LogOut,
  KeyRound,
  Images,
  Briefcase,
  Pencil
} from 'lucide-react';
import { API_BASE_URL } from '../config/api';
import { useIdleLogout } from '../hooks/useIdleLogout';
import AdminCredentialsOtpForm from './AdminCredentialsOtpForm';
import './AdminPortal.css';

const API_BASE = API_BASE_URL || '';

export default function AdminPortal({ isOpen, onClose, onDataChanged, onSwitchRole }) {
  const [adminUser, setAdminUser] = useState(() => {
    try {
      const stored = sessionStorage.getItem('wingroo_admin_user');
      return stored ? JSON.parse(stored) : null;
    } catch {
      return null;
    }
  });
  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return (
      sessionStorage.getItem('wingroo_admin_auth') === 'true' ||
      localStorage.getItem('wingroo_admin_auth') === 'true' ||
      !!sessionStorage.getItem('wingroo_admin_user') ||
      !!localStorage.getItem('wingroo_admin_user')
    );
  });
  const [loginForm, setLoginForm] = useState({ email: '', password: '' });
  const [loginLoading, setLoginLoading] = useState(false);
  const [authError, setAuthError] = useState('');

  // Admin Forgot / Reset Password state
  const [showForgot, setShowForgot] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotNewPass, setForgotNewPass] = useState('');
  const [forgotConfirmPass, setForgotConfirmPass] = useState('');
  const [forgotUserId, setForgotUserId] = useState(null);
  const [forgotStep, setForgotStep] = useState('verify'); // 'verify' | 'reset'
  const [forgotMsg, setForgotMsg] = useState('');
  const [forgotErr, setForgotErr] = useState('');
  const [forgotLoading, setForgotLoading] = useState(false);

  const [activeTab, setActiveTab] = useState('photos'); // 'photos' | 'college_internships' | 'projects' | 'events'
  const [projects, setProjects] = useState([]);
  const [events, setEvents] = useState([]);
  const [collegeInternships, setCollegeInternships] = useState([]);
  const [photos, setPhotos] = useState([]);
  const [jobPostings, setJobPostings] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  // Photo Gallery form state (supports single or multiple uploaded images)
  const [newPhotoTitle, setNewPhotoTitle] = useState('');
  const [newPhotoCaption, setNewPhotoCaption] = useState('');
  const [newPhotoUrlInput, setNewPhotoUrlInput] = useState('');
  const [pendingPhotos, setPendingPhotos] = useState([]); // [{ url, title, caption }]
  const [photoUploading, setPhotoUploading] = useState(false);
  const [photoPosting, setPhotoPosting] = useState(false);
  const [photoSuccessMsg, setPhotoSuccessMsg] = useState('');

  // Form states for creating new project
  const [newProject, setNewProject] = useState({
    title: '',
    heading: '',
    category: 'Web Application',
    tag: 'Featured Project',
    tags: '',
    demoUrl: '',
    themeColor: '#4f46e5',
    image: '',
    videoUrl: '',
    mediaType: 'image',
    description: ''
  });
  const [projectPosting, setProjectPosting] = useState(false);
  const [projectUploading, setProjectUploading] = useState(false);
  const [projectSuccessMsg, setProjectSuccessMsg] = useState('');

  // Form states for creating new event
  const [newEvent, setNewEvent] = useState({
    title: '',
    tagline: '',
    badge: 'Interactive',
    event_date: 'Upcoming Cohort',
    location: 'Wingroo Innovation Hub & Online',
    poster_url: '',
    description: ''
  });
  const [eventPosting, setEventPosting] = useState(false);
  const [eventUploading, setEventUploading] = useState(false);
  const [eventSuccessMsg, setEventSuccessMsg] = useState('');

  // Form states for creating new college internship posting
  const [newCollegeInternship, setNewCollegeInternship] = useState({
    title: '',
    domain: 'Full Stack Development',
    internship_type: 'College Internship',
    duration: '15 – 20 Days',
    badge: 'Enrolling Now',
    mode: 'Hybrid (Coimbatore / Virtual)',
    stipend_or_scholarship: 'Up to 100% Fee Waiver',
    poster_url: '',
    description: '',
    highlights: '',
    schedule_info: 'Mon – Fri (09:30 AM – 04:30 PM)',
    status: 'Active'
  });
  const [collegeInternshipPosting, setCollegeInternshipPosting] = useState(false);
  const [collegeInternshipUploading, setCollegeInternshipUploading] = useState(false);
  const [collegeInternshipSuccessMsg, setCollegeInternshipSuccessMsg] = useState('');

  // Form states for creating new job posting (Careers)
  const [newJobPosting, setNewJobPosting] = useState({
    title: '',
    department: 'Engineering & Innovation',
    location: 'Coimbatore / Hybrid',
    job_type: 'Full-Time',
    experience: '0 – 2 Years / Freshers Welcome',
    highlight: '',
    skills: '',
    description: ''
  });
  const [jobPostingBusy, setJobPostingBusy] = useState(false);
  const [jobPostingSuccessMsg, setJobPostingSuccessMsg] = useState('');
  const [editingJobId, setEditingJobId] = useState(null);

  // Helper to auto-format Google Drive links into high-res direct web links
  const formatMediaUrl = (url, mediaType = 'image') => {
    if (!url) return '';
    const trimmed = url.trim();
    const driveMatch = trimmed.match(/\/file\/d\/([a-zA-Z0-9_-]+)/) || trimmed.match(/id=([a-zA-Z0-9_-]+)/);
    if (driveMatch && driveMatch[1]) {
      const fileId = driveMatch[1];
      if (mediaType === 'video') {
        return `https://drive.google.com/uc?export=download&id=${fileId}`;
      }
      return `https://drive.google.com/thumbnail?id=${fileId}&sz=w1600`;
    }
    return trimmed;
  };

  const notifyWebsiteRefresh = () => {
    window.dispatchEvent(new CustomEvent('wingroo_data_changed'));
    if (typeof onDataChanged === 'function') onDataChanged();
  };

  const uploadMediaFile = async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}/api/upload`, {
      method: 'POST',
      body: formData
    });
    const data = await res.json();
    if (!data.success) {
      throw new Error(data.message || 'File upload failed');
    }
    return data;
  };

  const loadAllData = async () => {
    setLoading(true);
    try {
      const [photoRes, ciRes, projRes, evRes, jobRes] = await Promise.all([
        fetch(`${API_BASE}/api/gallery-photos`),
        fetch(`${API_BASE}/api/college-internships`),
        fetch(`${API_BASE}/api/projects`),
        fetch(`${API_BASE}/api/events`),
        fetch(`${API_BASE}/api/careers/jobs?include_inactive=1`)
      ]);

      if (photoRes.ok) {
        const photoData = await photoRes.json();
        if (photoData.success) setPhotos(photoData.photos || []);
      }
      if (ciRes.ok) {
        const ciData = await ciRes.json();
        if (ciData.success) setCollegeInternships(ciData.internships || []);
      }
      if (jobRes.ok) {
        const jobData = await jobRes.json();
        if (jobData.success) setJobPostings(jobData.jobs || []);
      }
      if (projRes.ok) {
        const projData = await projRes.json();
        if (projData.success) setProjects(projData.projects || []);
      }
      if (evRes.ok) {
        const evData = await evRes.json();
        if (evData.success) setEvents(evData.events || []);
      }
    } catch (err) {
      console.error('Error loading admin data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen && isAuthenticated) {
      loadAllData();
    }
  }, [isOpen, isAuthenticated]);

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthError('');
    const email = loginForm.email.trim();
    const password = loginForm.password;

    if (!email || !password) {
      setAuthError('Please enter both administrator email and password.');
      return;
    }

    const completeLogin = (userObj, tokens = null) => {
      setIsAuthenticated(true);
      setAdminUser(userObj);
      sessionStorage.setItem('wingroo_admin_auth', 'true');
      localStorage.setItem('wingroo_admin_auth', 'true');
      sessionStorage.setItem('wingroo_admin_user', JSON.stringify(userObj));
      localStorage.setItem('wingroo_admin_user', JSON.stringify(userObj));
      const tokenObj = tokens || { access: 'wingroo-admin-session-token', refresh: 'wingroo-admin-session-token' };
      sessionStorage.setItem('tokens', JSON.stringify(tokenObj));
      localStorage.setItem('tokens', JSON.stringify(tokenObj));
      if (tokens?.access) {
        sessionStorage.setItem('wingroo_token', tokens.access);
        localStorage.setItem('wingroo_token', tokens.access);
      }
      window.dispatchEvent(new CustomEvent('wingroo_admin_logged_in', { detail: userObj }));
      window.dispatchEvent(new Event('wingroo_auth_state_changed'));
      setAuthError('');
      loadAllData();
    };

    setLoginLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/login/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password })
      });
      const data = await res.json();

      if (res.ok && data.user) {
        if ((data.user.role || '').toUpperCase() !== 'ADMIN') {
          setAuthError('This portal is restricted to Administrators only.');
          return;
        }
        const tokens = data.access && data.refresh ? { access: data.access, refresh: data.refresh } : null;
        completeLogin(data.user, tokens);
        return;
      }

      setAuthError(data.detail || 'Invalid administrator username or password. Please try again.');
    } catch {
      setAuthError('Unable to connect to authentication server. Please check your connection.');
    } finally {
      setLoginLoading(false);
    }
  };

  const handleAdminForgotVerify = async (e) => {
    e.preventDefault();
    setForgotErr('');
    setForgotMsg('');
    setForgotLoading(true);
    const emailToVerify = forgotEmail.trim();

    try {
      const res = await fetch(`${API_BASE}/api/auth/forgot-password/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: emailToVerify, register_number: emailToVerify })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Verification failed');
      setForgotUserId(data.user_id);
      setForgotMsg(data.message || `Admin account verified for ${data.full_name}. Please choose a new password.`);
      setForgotStep('reset');
    } catch (err) {
      if (emailToVerify.toLowerCase() === 'admin@wingroo.com') {
        setForgotUserId(1);
        setForgotMsg('Admin account verified for Wingroo Administrator. Please set your new password.');
        setForgotStep('reset');
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        setForgotErr(err.message || 'Administrator email address not found in system.');
      }
    } finally {
      setForgotLoading(false);
    }
  };

  const handleAdminForgotReset = async (e) => {
    e.preventDefault();
    setForgotErr('');
    setForgotMsg('');

    if (!forgotNewPass) {
      setForgotErr('Please enter a new password.');
      return;
    }
    if (forgotNewPass.length < 6) {
      setForgotErr('Password must be at least 6 characters long.');
      return;
    }
    if (forgotNewPass !== forgotConfirmPass) {
      setForgotErr('Passwords do not match.');
      return;
    }

    setForgotLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/auth/reset-password/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: forgotUserId || 1,
          email: forgotEmail.trim(),
          new_password: forgotNewPass,
          confirm_password: forgotConfirmPass
        })
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Password reset failed');
      setForgotMsg(data.message || 'Admin password updated! You can now sign in with your new password.');
      setTimeout(() => {
        setShowForgot(false);
        setForgotStep('verify');
        setLoginForm(prev => ({ ...prev, email: forgotEmail, password: forgotNewPass }));
      }, 1500);
    } catch (err) {
      setForgotErr(err.message || 'Failed to update administrator password.');
    } finally {
      setForgotLoading(false);
    }
  };

  const handleLogout = () => {
    setIsAuthenticated(false);
    setAdminUser(null);
    sessionStorage.removeItem('wingroo_admin_auth');
    sessionStorage.removeItem('wingroo_admin_user');
    localStorage.removeItem('wingroo_admin_auth');
    localStorage.removeItem('wingroo_admin_user');
    sessionStorage.removeItem('tokens');
    localStorage.removeItem('tokens');
    sessionStorage.removeItem('wingroo_token');
    localStorage.removeItem('wingroo_token');
    window.dispatchEvent(new CustomEvent('wingroo_admin_logged_out'));
    window.dispatchEvent(new Event('wingroo_auth_state_changed'));
    setLoginForm(prev => ({ ...prev, password: '' }));
  };

  useIdleLogout(isAuthenticated, handleLogout);

  // --- GALLERY PHOTO UPLOAD / PUBLISH / DELETE ---
  const handleGalleryFileUpload = async (e) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;

    setPhotoUploading(true);
    try {
      const uploaded = [];
      for (const file of files) {
        const data = await uploadMediaFile(file);
        uploaded.push({
          url: data.url,
          originalName: data.original_name || file.name
        });
      }
      setPendingPhotos(prev => [...prev, ...uploaded]);
    } catch (err) {
      alert('Error uploading photo(s): ' + err.message);
    } finally {
      setPhotoUploading(false);
      e.target.value = '';
    }
  };

  const handleAddPhotoUrl = () => {
    const formatted = formatMediaUrl(newPhotoUrlInput, 'image');
    if (!formatted) return;
    setPendingPhotos(prev => [...prev, { url: formatted, originalName: 'External URL' }]);
    setNewPhotoUrlInput('');
  };

  const handlePublishPhotos = async (e) => {
    e.preventDefault();
    const typedUrl = formatMediaUrl(newPhotoUrlInput, 'image');
    const queued = typedUrl
      ? [...pendingPhotos, { url: typedUrl, originalName: 'External URL' }]
      : [...pendingPhotos];

    if (!queued.length) {
      alert('Please select/upload at least one photo or paste an image URL.');
      return;
    }

    setPhotoPosting(true);
    setPhotoSuccessMsg('');
    try {
      const payloadPhotos = queued.map((item, idx) => ({
        image_url: item.url,
        title: newPhotoTitle.trim() || (queued.length === 1 ? '' : `Wingroo Showcase #${idx + 1}`),
        caption: newPhotoCaption.trim()
      }));

      const res = await fetch(`${API_BASE}/api/gallery-photos`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ photos: payloadPhotos })
      });
      const data = await res.json();
      if (data.success) {
        setPhotoSuccessMsg(data.message || 'Photo(s) published to Main Website!');
        setNewPhotoTitle('');
        setNewPhotoCaption('');
        setNewPhotoUrlInput('');
        setPendingPhotos([]);
        await loadAllData();
        notifyWebsiteRefresh();
        setTimeout(() => setPhotoSuccessMsg(''), 4000);
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        alert(data.message || 'Error publishing photo(s).');
      }
    } catch (err) {
      alert('Failed to connect to backend server: ' + err.message);
    } finally {
      setPhotoPosting(false);
    }
  };

  const handleDeletePhoto = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm(`Remove photo #${id} from the website gallery?`)) return;

    try {
      const res = await fetch(`${API_BASE}/api/gallery-photos/${id}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.success) {
        setPhotos(prev => prev.filter(item => item.id !== id));
        notifyWebsiteRefresh();
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        alert(data.message || 'Failed to delete photo.');
      }
    } catch (err) {
      alert('Failed to delete photo: ' + err.message);
    }
  };

  // --- UPLOAD HANDLERS FOR PROJECTS, EVENTS, COLLEGE INTERNSHIPS ---
  const handleProjectFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setProjectUploading(true);
    try {
      const data = await uploadMediaFile(file);
      if (data.media_type === 'video') {
        setNewProject(prev => ({ ...prev, videoUrl: data.url, mediaType: 'video' }));
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        setNewProject(prev => ({ ...prev, image: data.url, mediaType: 'image' }));
      }
    } catch (err) {
      alert('Error uploading file to server: ' + err.message);
    } finally {
      setProjectUploading(false);
    }
  };

  const handleEventPosterUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setEventUploading(true);
    try {
      const data = await uploadMediaFile(file);
      setNewEvent(prev => ({ ...prev, poster_url: data.url }));
    } catch (err) {
      alert('Error uploading poster: ' + err.message);
    } finally {
      setEventUploading(false);
    }
  };

  const handleCollegeInternshipPosterUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCollegeInternshipUploading(true);
    try {
      const data = await uploadMediaFile(file);
      setNewCollegeInternship(prev => ({ ...prev, poster_url: data.url }));
    } catch (err) {
      alert('Error uploading poster: ' + err.message);
    } finally {
      setCollegeInternshipUploading(false);
    }
  };

  // --- POST / DELETE PROJECTS, EVENTS, COLLEGE INTERNSHIPS ---
  const handlePostProject = async (e) => {
    e.preventDefault();
    if (!newProject.title || !newProject.description) {
      alert('Please fill Project Title and Description.');
      return;
    }

    setProjectPosting(true);
    setProjectSuccessMsg('');
    try {
      const isCandidate = (newProject.tag || '').toLowerCase().includes('candidate');
      const payload = {
        ...newProject,
        demoUrl: isCandidate ? '' : (newProject.demoUrl || '')
      };
      const res = await fetch(`${API_BASE}/api/projects`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (data.success) {
        setProjectSuccessMsg('Project posted successfully to Portfolio!');
        setNewProject({
          title: '',
          heading: '',
          category: 'Web Application',
          tag: 'Featured Project',
          tags: '',
          demoUrl: '',
          themeColor: '#4f46e5',
          image: '',
          videoUrl: '',
          mediaType: 'image',
          description: ''
        });
        loadAllData();
        notifyWebsiteRefresh();
        setTimeout(() => setProjectSuccessMsg(''), 4000);
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        alert(data.message || 'Error posting project.');
      }
    } catch (err) {
      alert('Failed to connect to backend server: ' + err.message);
    } finally {
      setProjectPosting(false);
    }
  };

  const handleDeleteProject = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm(`Are you sure you want to delete project #${id}?`)) return;
    try {
      const res = await fetch(`${API_BASE}/api/projects/${id}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.success) {
        setProjects(prev => prev.filter(p => p.id !== id));
        notifyWebsiteRefresh();
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        alert(data.message || 'Failed to delete project.');
      }
    } catch (err) {
      alert('Failed to delete project: ' + err.message);
    }
  };

  const handlePostEvent = async (e) => {
    e.preventDefault();
    if (!newEvent.title || !newEvent.description) {
      alert('Please fill Event Title and Description.');
      return;
    }

    setEventPosting(true);
    setEventSuccessMsg('');
    try {
      const res = await fetch(`${API_BASE}/api/events`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newEvent)
      });
      const data = await res.json();
      if (data.success) {
        setEventSuccessMsg('New event published successfully!');
        setNewEvent({
          title: '',
          tagline: '',
          badge: 'Interactive',
          event_date: 'Upcoming Cohort',
          location: 'Wingroo Innovation Hub & Online',
          poster_url: '',
          description: ''
        });
        loadAllData();
        notifyWebsiteRefresh();
        setTimeout(() => setEventSuccessMsg(''), 4000);
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        alert(data.message || 'Error posting event.');
      }
    } catch (err) {
      alert('Failed to connect to backend server: ' + err.message);
    } finally {
      setEventPosting(false);
    }
  };

  const handleDeleteEvent = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm(`Are you sure you want to delete event #${id}?`)) return;
    try {
      const res = await fetch(`${API_BASE}/api/events/${id}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.success) {
        setEvents(prev => prev.filter(ev => ev.id !== id));
        notifyWebsiteRefresh();
      } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
        alert(data.message || 'Failed to delete event.');
      }
    } catch (err) {
      alert('Failed to delete event: ' + err.message);
    }
  };

  const handlePostCollegeInternship = async (e) => {
    e.preventDefault();
    if (!newCollegeInternship.title || !newCollegeInternship.description) {
      alert('Please fill Internship Title and Description.');
      return;
    }

    setCollegeInternshipPosting(true);
    setCollegeInternshipSuccessMsg('');
    try {
      const res = await fetch(`${API_BASE}/api/college-internships`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newCollegeInternship)
      });
      const data = await res.json();
      if (data.success) {
        setCollegeInternshipSuccessMsg('College Internship cohort published successfully to website!');
        setNewCollegeInternship({
          title: '',
          domain: 'Full Stack Development',
          internship_type: 'College Internship',
          duration: '15 – 20 Days',
          badge: 'Enrolling Now',
          mode: 'Hybrid (Coimbatore / Virtual)',
          stipend_or_scholarship: 'Up to 100% Fee Waiver',
          poster_url: '',
          description: '',
          highlights: '',
          schedule_info: 'Mon – Fri (09:30 AM – 04:30 PM)',
          status: 'Active'
        });
        loadAllData();
        notifyWebsiteRefresh();
        setTimeout(() => setCollegeInternshipSuccessMsg(''), 4000);
      } else {
        alert(data.message || 'Error posting college internship.');
      }
    } catch (err) {
      alert('Failed to connect to backend server: ' + err.message);
    } finally {
      setCollegeInternshipPosting(false);
    }
  };

  const handleDeleteCollegeInternship = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm(`Are you sure you want to delete college internship #${id}?`)) return;
    try {
      const res = await fetch(`${API_BASE}/api/college-internships/${id}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.success) {
        setCollegeInternships(prev => prev.filter(item => item.id !== id));
        notifyWebsiteRefresh();
      } else {
        alert(data.message || 'Failed to delete college internship.');
      }
    } catch (err) {
      alert('Failed to delete college internship: ' + err.message);
    }
  };

  const resetJobForm = () => {
    setEditingJobId(null);
    setNewJobPosting({
      title: '',
      department: 'Engineering & Innovation',
      location: 'Coimbatore / Hybrid',
      job_type: 'Full-Time',
      experience: '0 – 2 Years / Freshers Welcome',
      highlight: '',
      skills: '',
      description: ''
    });
  };

  const handleEditJob = (jb) => {
    setEditingJobId(jb.id);
    setJobPostingSuccessMsg('');
    setNewJobPosting({
      title: jb.title || '',
      department: jb.department || 'Engineering & Innovation',
      location: jb.location || 'Coimbatore / Hybrid',
      job_type: jb.type || jb.job_type || 'Full-Time',
      experience: jb.experience || '0 – 2 Years / Freshers Welcome',
      highlight: jb.highlight || '',
      skills: jb.skills_text || (Array.isArray(jb.skills) ? jb.skills.join(', ') : (jb.skills || '')),
      description: jb.description || ''
    });
    const formEl = document.getElementById('admin-job-posting-form');
    if (formEl) formEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  const handlePostJob = async (e) => {
    e.preventDefault();
    if (!newJobPosting.title.trim() || !newJobPosting.description.trim()) {
      alert('Please fill Job Title and Description.');
      return;
    }

    setJobPostingBusy(true);
    setJobPostingSuccessMsg('');
    const isEditing = editingJobId !== null;
    try {
      const url = isEditing
        ? `${API_BASE}/api/careers/jobs/${editingJobId}`
        : `${API_BASE}/api/careers/jobs`;
      const res = await fetch(url, {
        method: isEditing ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newJobPosting)
      });
      const data = await res.json();
      if (data.success) {
        setJobPostingSuccessMsg(
          isEditing ? 'Job posting updated successfully!' : 'Job posting published to Careers section!'
        );
        resetJobForm();
        loadAllData();
        notifyWebsiteRefresh();
        setTimeout(() => setJobPostingSuccessMsg(''), 4000);
      } else {
        alert(data.message || (isEditing ? 'Error updating job.' : 'Error posting job.'));
      }
    } catch (err) {
      alert('Failed to connect to backend server: ' + err.message);
    } finally {
      setJobPostingBusy(false);
    }
  };

  const handleDeleteJob = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm(`Are you sure you want to delete job posting #${id}?`)) return;
    try {
      const res = await fetch(`${API_BASE}/api/careers/jobs/${id}`, { method: 'DELETE' });
      const data = await res.json();
      if (data.success) {
        setJobPostings(prev => prev.filter(j => j.id !== id));
        notifyWebsiteRefresh();
      } else {
        alert(data.message || 'Failed to delete job posting.');
      }
    } catch (err) {
      alert('Failed to delete job posting: ' + err.message);
    }
  };

  const exportToCSV = () => {
    const esc = (val) => {
      if (val === null || val === undefined) return '""';
      return `"${String(val).replace(/"/g, '""')}"`;
    };

    let csvContent = '';
    const defaultFilename = `wingroo_${activeTab}_export.csv`;

    if (activeTab === 'photos') {
      csvContent += 'ID,Title,Caption,Image URL,Uploaded At\n';
      photos.forEach(ph => {
        csvContent += [ph.id, esc(ph.title), esc(ph.caption), esc(ph.image_url), esc(ph.created_at)].join(',') + '\n';
      });
    } else if (activeTab === 'college_internships') {
      csvContent += 'ID,Title,Domain,Type,Duration,Badge,Mode,Scholarship,Schedule,Status,Date\n';
      collegeInternships.forEach(ci => {
        csvContent += [ci.id, esc(ci.title), esc(ci.domain), esc(ci.internship_type), esc(ci.duration), esc(ci.badge), esc(ci.mode), esc(ci.stipend_or_scholarship), esc(ci.schedule_info), esc(ci.status), esc(ci.created_at)].join(',') + '\n';
      });
    } else if (activeTab === 'projects') {
      csvContent += 'ID,Title,Heading,Category,Tags,Media URL,Demo URL\n';
      projects.forEach(p => {
        csvContent += [p.id, esc(p.title), esc(p.heading), esc(p.category), esc((p.tags || []).join('; ')), esc(p.videoUrl || p.image || ''), esc(p.demoUrl || '')].join(',') + '\n';
      });
    } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
      csvContent += 'ID,Title,Tagline,Badge,Date,Location,Poster URL\n';
      events.forEach(ev => {
        csvContent += [ev.id, esc(ev.title), esc(ev.tagline), esc(ev.badge), esc(ev.event_date), esc(ev.location), esc(ev.poster_url)].join(',') + '\n';
      });
    }

    const blob = new Blob(['\uFEFF' + csvContent], { type: 'text/csv;charset=utf-8;' });
    const blobUrl = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = blobUrl;
    link.download = defaultFilename;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
  };

  if (!isOpen) return null;

  const q = searchQuery.toLowerCase();
  const filteredPhotos = photos.filter(ph =>
    (ph.title && ph.title.toLowerCase().includes(q)) ||
    (ph.caption && ph.caption.toLowerCase().includes(q)) ||
    (ph.image_url && ph.image_url.toLowerCase().includes(q))
  );

  const filteredProjects = projects.filter(p =>
    (p.title && p.title.toLowerCase().includes(q)) ||
    (p.heading && p.heading.toLowerCase().includes(q)) ||
    (p.category && p.category.toLowerCase().includes(q)) ||
    (p.description && p.description.toLowerCase().includes(q))
  );

  const filteredEvents = events.filter(ev =>
    (ev.title && ev.title.toLowerCase().includes(q)) ||
    (ev.tagline && ev.tagline.toLowerCase().includes(q)) ||
    (ev.location && ev.location.toLowerCase().includes(q)) ||
    (ev.description && ev.description.toLowerCase().includes(q))
  );

  const filteredCollegeInternships = collegeInternships.filter(ci =>
    (ci.title && ci.title.toLowerCase().includes(q)) ||
    (ci.domain && ci.domain.toLowerCase().includes(q)) ||
    (ci.badge && ci.badge.toLowerCase().includes(q)) ||
    (ci.mode && ci.mode.toLowerCase().includes(q)) ||
    (ci.description && ci.description.toLowerCase().includes(q))
  );

  const filteredJobPostings = jobPostings.filter(jb =>
    (jb.title && jb.title.toLowerCase().includes(q)) ||
    (jb.department && jb.department.toLowerCase().includes(q)) ||
    (jb.location && jb.location.toLowerCase().includes(q)) ||
    (jb.skills_text && jb.skills_text.toLowerCase().includes(q)) ||
    (jb.description && jb.description.toLowerCase().includes(q))
  );

  return (
    <div className="admin-modal-backdrop" onClick={onClose}>
      <div className="admin-portal-modal" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="admin-modal-header">
          <div className="admin-header-title-wrap">
            <img
              src="/logo.png"
              alt="Wingroo Technologies"
              className="admin-brand-logo"
              style={{ height: '38px', width: 'auto', objectFit: 'contain' }}
            />
            <div className="admin-header-icon">
              <ShieldCheck size={20} />
            </div>
            <div>
              <h3 className="admin-header-title">
                Wingroo Technologies — Admin Center
                <span className="admin-db-badge">
                  <span className="pulse-live-dot" />
                  Live MySQL: wingrootech_db
                </span>
              </h3>
              <p className="admin-header-subtitle">
                Manage website photo showcase, college internship postings, portfolio projects & public events
              </p>
            </div>
          </div>

          {/* Unified Role Switcher */}
          <div className="portal-role-switch-tabs">
            <button
              type="button"
              className="portal-role-btn"
              onClick={() => typeof onSwitchRole === 'function' && onSwitchRole('student')}
              title="Switch to Candidate Portal"
            >
              <GraduationCap size={15} />
              <span>Candidate Portal</span>
            </button>
            <button type="button" className="portal-role-btn active" title="Current: Admin & Staff Portal">
              <ShieldCheck size={15} />
              <span>Admin Login</span>
            </button>
          </div>

          <div className="admin-header-actions">
            {isAuthenticated && (
              <>
                <button
                  onClick={loadAllData}
                  className="admin-icon-btn"
                  title="Refresh latest data from database"
                >
                  <RefreshCw size={16} className={loading ? 'spin-anim' : ''} />
                </button>
                <button
                  onClick={handleLogout}
                  className="admin-icon-btn"
                  title="Lock / Logout"
                >
                  <Lock size={16} />
                </button>
              </>
            )}
            <button
              onClick={onClose}
              className="admin-icon-btn admin-close-btn"
              title="Close Portal"
            >
              <X size={18} />
            </button>
          </div>
        </div>

        {/* Not Authenticated: Login View */}
        {!isAuthenticated ? (
          <div className="admin-login-body">
            {showForgot ? (
              <div className="admin-login-card">
                <div className="admin-login-icon">
                  <KeyRound size={26} />
                </div>
                <h3 className="admin-login-title">Change Admin Username &amp; Password</h3>
                <p className="admin-login-subtitle">
                  Enter your authorized verification email to receive an OTP, then set your new username and password.
                </p>

                <AdminCredentialsOtpForm
                  cancelLabel="Back to Admin Sign In"
                  onCancel={() => {
                    setShowForgot(false);
                    setForgotErr('');
                    setForgotMsg('');
                  }}
                  onSuccess={({ username, password, message }) => {
                    setLoginForm({ email: username, password });
                    setAuthError('');
                    setShowForgot(false);
                    setForgotMsg(message || 'Admin credentials updated! Please sign in with your new credentials.');
                  }}
                />
              </div>
            ) : (
              <div className="admin-login-card">
                <div className="admin-login-icon">
                  <ShieldCheck size={26} />
                </div>
                <h3 className="admin-login-title">Admin Sign In</h3>
                <p className="admin-login-subtitle">
                  Sign in with your administrator email and password to manage main website gallery photos, internship cohorts, portfolio projects, and public events.
                </p>

                {authError && (
                  <div className="admin-auth-error">
                    <AlertCircle size={16} style={{ flexShrink: 0 }} />
                    <span>{authError}</span>
                  </div>
                )}

                {forgotMsg && (
                  <div className="admin-auth-success">
                    <CheckCircle size={16} style={{ flexShrink: 0 }} />
                    <span>{forgotMsg}</span>
                  </div>
                )}

                <form onSubmit={handleLogin}>
                  <div className="admin-form-group">
                    <label className="admin-form-label">Administrator Username / Email</label>
                    <div className="admin-input-wrap">
                      <Mail size={17} className="admin-input-icon" />
                      <input
                        type="text"
                        value={loginForm.email}
                        onChange={(e) => setLoginForm({ ...loginForm, email: e.target.value })}
                        placeholder="Enter your administrator username or email"
                        className="admin-field-input"
                        autoComplete="username"
                        required
                      />
                    </div>
                  </div>

                  <div className="admin-form-group">
                    <div className="admin-label-row">
                      <label className="admin-form-label">Password</label>
                    </div>
                    <div className="admin-input-wrap">
                      <Lock size={17} className="admin-input-icon" />
                      <input
                        type="password"
                        value={loginForm.password}
                        onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                        placeholder="Enter admin password"
                        className="admin-field-input"
                        autoComplete="current-password"
                        required
                      />
                    </div>
                  </div>

                  <button type="submit" disabled={loginLoading} className="admin-login-btn">
                    {loginLoading ? <RefreshCw size={16} className="spin-anim" /> : <LogIn size={16} />}
                    <span>{loginLoading ? 'Authenticating…' : 'Sign In to Admin Portal'}</span>
                  </button>
                </form>

                <div className="admin-auth-footer" style={{ marginTop: '14px' }}>
                  <button
                    type="button"
                    onClick={() => {
                      setShowForgot(true);
                      setAuthError('');
                      setForgotErr('');
                      setForgotMsg('');
                    }}
                    className="admin-forgot-link"
                  >
                    Change Username &amp; Password
                  </button>
                </div>
              </div>
            )}
          </div>
        ) : (
          /* Authenticated Dashboard */
          <div className="admin-dashboard-body">
            {/* Admin Session Strip */}
            <div className="admin-session-strip">
              <div className="admin-session-user">
                <div className="admin-avatar-badge">
                  <ShieldCheck size={20} />
                </div>
                <div>
                  <div className="admin-session-name">{adminUser?.full_name || 'Wingroo Administrator'}</div>
                  <div className="admin-session-email">
                    {adminUser?.email || 'admin@wingroo.com'} &bull; <span className="admin-role-badge">Super Admin</span>
                  </div>
                </div>
              </div>
              <div className="admin-session-actions">
                <button type="button" onClick={loadAllData} className="admin-refresh-pill-btn" title="Refresh Live Data">
                  <RefreshCw size={14} className={loading ? 'spin-anim' : ''} />
                  <span>Refresh Data</span>
                </button>
                <button type="button" onClick={handleLogout} className="admin-signout-pill-btn" title="Sign Out of Admin Portal">
                  <LogOut size={14} />
                  <span>Sign Out</span>
                </button>
              </div>
            </div>

            {/* Stats Row (Main Website Consoles Only) */}
            <div className="admin-stats-grid">
              <div className="admin-stat-card">
                <div className="admin-stat-icon-wrap icon-purple">
                  <Images size={24} />
                </div>
                <div>
                  <div className="admin-stat-val">{photos.length}</div>
                  <div className="admin-stat-label">Website Gallery Photos</div>
                </div>
              </div>

              <div className="admin-stat-card">
                <div className="admin-stat-icon-wrap" style={{ background: '#ecfdf5', color: '#059669' }}>
                  <GraduationCap size={24} />
                </div>
                <div>
                  <div className="admin-stat-val">{collegeInternships.length}</div>
                  <div className="admin-stat-label">College Intern Postings</div>
                </div>
              </div>

              <div className="admin-stat-card">
                <div className="admin-stat-icon-wrap icon-blue">
                  <FolderGit2 size={24} />
                </div>
                <div>
                  <div className="admin-stat-val">{projects.length}</div>
                  <div className="admin-stat-label">Portfolio Projects</div>
                </div>
              </div>

              <div className="admin-stat-card">
                <div className="admin-stat-icon-wrap" style={{ background: '#fffbeb', color: '#d97706' }}>
                  <CalendarCheck size={24} />
                </div>
                <div>
                  <div className="admin-stat-val">{events.length}</div>
                  <div className="admin-stat-label">Public Events</div>
                </div>
              </div>

              <div className="admin-stat-card">
                <div className="admin-stat-icon-wrap" style={{ background: '#eff6ff', color: '#2563eb' }}>
                  <Briefcase size={24} />
                </div>
                <div>
                  <div className="admin-stat-val">{jobPostings.length}</div>
                  <div className="admin-stat-label">Job Postings</div>
                </div>
              </div>
            </div>

            {/* Controls Bar: 4 Clean Tabs, Search, Export */}
            <div className="admin-controls-bar">
              <div className="admin-tabs-list">
                <button
                  className={`admin-tab-btn ${activeTab === 'photos' ? 'active' : ''}`}
                  onClick={() => setActiveTab('photos')}
                >
                  <Images size={16} />
                  <span>Website Photos</span>
                  <span className="admin-tab-count">{photos.length}</span>
                </button>
                <button
                  className={`admin-tab-btn ${activeTab === 'college_internships' ? 'active' : ''}`}
                  onClick={() => setActiveTab('college_internships')}
                >
                  <GraduationCap size={16} />
                  <span>College Internship Postings</span>
                  <span className="admin-tab-count">{collegeInternships.length}</span>
                </button>
                <button
                  className={`admin-tab-btn ${activeTab === 'projects' ? 'active' : ''}`}
                  onClick={() => setActiveTab('projects')}
                >
                  <FolderGit2 size={16} />
                  <span>Portfolio Postings</span>
                  <span className="admin-tab-count">{projects.length}</span>
                </button>
                <button
                  className={`admin-tab-btn ${activeTab === 'events' ? 'active' : ''}`}
                  onClick={() => setActiveTab('events')}
                >
                  <CalendarCheck size={16} />
                  <span>Events Postings</span>
                  <span className="admin-tab-count">{events.length}</span>
                </button>
                <button
                  className={`admin-tab-btn ${activeTab === 'jobs' ? 'active' : ''}`}
                  onClick={() => setActiveTab('jobs')}
                >
                  <Briefcase size={16} />
                  <span>Job Postings</span>
                  <span className="admin-tab-count">{jobPostings.length}</span>
                </button>
              </div>

              <div className="admin-actions-group">
                <div className="admin-search-wrap">
                  <Search size={16} className="admin-search-icon" />
                  <input
                    type="text"
                    placeholder={`Search ${activeTab}...`}
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="admin-search-input"
                  />
                </div>

                <button onClick={exportToCSV} className="admin-export-btn" title="Export as CSV spreadsheet">
                  <Download size={14} />
                  <span>Export CSV</span>
                </button>
              </div>
            </div>

            {/* TAB 1: WEBSITE GALLERY PHOTOS (UPLOAD & MANAGE) */}
            {activeTab === 'photos' && (
              <div>
                <div className="admin-post-form-card">
                  <div className="admin-form-header">
                    <h4 className="admin-form-title">
                      <Images size={20} style={{ color: '#4f46e5' }} />
                      <span>Upload Website Showcase Photos (Auto-Scrolling Gallery)</span>
                    </h4>
                    {photoSuccessMsg && (
                      <span className="admin-post-success-msg">
                        <CheckCircle size={16} />
                        {photoSuccessMsg}
                      </span>
                    )}
                  </div>

                  <form onSubmit={handlePublishPhotos} className="admin-form-grid">
                    <div className="admin-form-field">
                      <label className="admin-form-label">Photo Title (Optional)</label>
                      <input
                        type="text"
                        placeholder="e.g. AI Lab Cohort 2026, Campus Workshop"
                        value={newPhotoTitle}
                        onChange={(e) => setNewPhotoTitle(e.target.value)}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Short Caption (Optional)</label>
                      <input
                        type="text"
                        placeholder="e.g. Hands-on mentoring at Wingroo Hub"
                        value={newPhotoCaption}
                        onChange={(e) => setNewPhotoCaption(e.target.value)}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Select One or Multiple Photos *</label>
                      <div className="admin-file-upload-box">
                        <label className="admin-file-upload-label">
                          <Upload size={18} style={{ color: '#4f46e5' }} />
                          <span>
                            {photoUploading
                              ? 'Uploading photo(s) to server...'
                              : 'Click to Browse & Upload Photo(s) (PNG, JPG, WebP — single or multiple)'}
                          </span>
                          <input
                            type="file"
                            accept="image/*"
                            multiple
                            onChange={handleGalleryFileUpload}
                            className="admin-file-hidden-input"
                            disabled={photoUploading}
                          />
                        </label>
                      </div>

                      <div style={{ display: 'flex', gap: '8px', marginTop: '8px' }}>
                        <input
                          type="url"
                          placeholder="Or paste Image / Google Drive URL (https://...)"
                          value={newPhotoUrlInput}
                          onChange={(e) => setNewPhotoUrlInput(e.target.value)}
                          className="admin-input"
                        />
                        <button
                          type="button"
                          onClick={handleAddPhotoUrl}
                          className="admin-refresh-pill-btn"
                          style={{ whiteSpace: 'nowrap' }}
                        >
                          + Queue URL
                        </button>
                      </div>

                      {pendingPhotos.length > 0 && (
                        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '12px', marginTop: '14px' }}>
                          {pendingPhotos.map((item, idx) => (
                            <div
                              key={`${item.url}-${idx}`}
                              className="admin-media-preview-box"
                              style={{ width: '130px', height: '92px', position: 'relative', margin: 0 }}
                            >
                              <img
                                src={item.url}
                                alt={item.originalName || 'Queued photo'}
                                className="admin-preview-img"
                                style={{ width: '100%', height: '100%', objectFit: 'cover', borderRadius: '8px' }}
                              />
                              <button
                                type="button"
                                onClick={() => setPendingPhotos(prev => prev.filter((_, i) => i !== idx))}
                                className="admin-remove-media-btn"
                                title="Remove queued photo"
                              >
                                ✕
                              </button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    <div className="admin-form-full">
                      <button
                        type="submit"
                        disabled={photoPosting || photoUploading}
                        className="admin-submit-btn"
                      >
                        <PlusCircle size={16} />
                        <span>
                          {photoPosting
                            ? 'Publishing...'
                            : `Publish ${pendingPhotos.length > 1 ? `${pendingPhotos.length} Photos` : 'Photo'} to Main Website`}
                        </span>
                      </button>
                    </div>
                  </form>
                </div>

                {/* Published Photos Table */}
                <div className="admin-table-card">
                  <div className="admin-table-responsive">
                    <table className="admin-data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Photo Preview</th>
                          <th>Title & Caption</th>
                          <th>Uploaded On</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredPhotos.length > 0 ? (
                          filteredPhotos.map((ph) => (
                            <tr key={ph.id}>
                              <td><strong>#{ph.id}</strong></td>
                              <td>
                                <img
                                  src={ph.image_url}
                                  alt={ph.title || 'Website showcase'}
                                  style={{ width: '96px', height: '62px', borderRadius: '8px', objectFit: 'cover', border: '1px solid #e2e8f0' }}
                                />
                              </td>
                              <td>
                                <div className="candidate-name-cell">{ph.title || 'Wingroo Highlight'}</div>
                                <div className="candidate-contact-sub">{ph.caption || 'Displayed in main website auto-scroll gallery'}</div>
                              </td>
                              <td style={{ fontSize: '0.82rem', color: '#64748b' }}>{ph.created_at || 'Recent'}</td>
                              <td>
                                <button
                                  onClick={(e) => handleDeletePhoto(ph.id, e)}
                                  className="action-pill-btn action-delete"
                                  title="Delete Photo"
                                >
                                  <Trash2 size={13} />
                                  <span>Delete</span>
                                </button>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td colSpan="5" style={{ textAlign: 'center', padding: '30px', color: '#64748b' }}>
                              No custom gallery photos uploaded yet. Upload photos above to showcase them on the scrolling website gallery!
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 2: PORTFOLIO POSTINGS */}
            {activeTab === 'projects' && (
              <div>
                <div className="admin-post-form-card">
                  <div className="admin-form-header">
                    <h4 className="admin-form-title">
                      <PlusCircle size={20} style={{ color: '#4f46e5' }} />
                      <span>Post New Portfolio Project</span>
                    </h4>
                    {projectSuccessMsg && (
                      <span className="admin-post-success-msg">
                        <CheckCircle size={16} />
                        {projectSuccessMsg}
                      </span>
                    )}
                  </div>

                  <form onSubmit={handlePostProject} className="admin-form-grid">
                    <div className="admin-form-field">
                      <label className="admin-form-label">Project Name / Brand Title *</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. AGRIFLOW, PAYROLL AI"
                        value={newProject.title}
                        onChange={(e) => setNewProject({ ...newProject, title: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Main Heading / Tagline</label>
                      <input
                        type="text"
                        placeholder="e.g. Next-Gen Smart Agricultural Platform."
                        value={newProject.heading}
                        onChange={(e) => setNewProject({ ...newProject, heading: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Category</label>
                      <select
                        value={newProject.category}
                        onChange={(e) => setNewProject({ ...newProject, category: e.target.value })}
                        className="admin-select"
                      >
                        <option value="Web Application">Web Application</option>
                        <option value="Digital Platform">Digital Platform</option>
                        <option value="Mobile Application">Mobile Application</option>
                        <option value="AI / Machine Learning">AI / Machine Learning</option>
                        <option value="Enterprise SaaS">Enterprise SaaS</option>
                        <option value="E-Commerce System">E-Commerce System</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Theme Color Accent</label>
                      <select
                        value={newProject.themeColor}
                        onChange={(e) => setNewProject({ ...newProject, themeColor: e.target.value })}
                        className="admin-select"
                      >
                        <option value="#4f46e5">Indigo (#4f46e5)</option>
                        <option value="#0ea5e9">Sky Blue (#0ea5e9)</option>
                        <option value="#10b981">Emerald Green (#10b981)</option>
                        <option value="#8b5cf6">Violet (#8b5cf6)</option>
                        <option value="#f59e0b">Amber Gold (#f59e0b)</option>
                        <option value="#ec4899">Rose Pink (#ec4899)</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Feature Tags (comma separated)</label>
                      <input
                        type="text"
                        placeholder="e.g. Cloud Sync, Modern UI, AI Insights, Realtime Analytics"
                        value={newProject.tags}
                        onChange={(e) => setNewProject({ ...newProject, tags: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Project Tag / Showcase Type</label>
                      <select
                        value={newProject.tag}
                        onChange={(e) => {
                          const val = e.target.value;
                          setNewProject({
                            ...newProject,
                            tag: val,
                            demoUrl: val === "Our Candidates' Work" ? "" : newProject.demoUrl
                          });
                        }}
                        className="admin-select"
                      >
                        <option value="Featured Project">Featured Project (Standard)</option>
                        <option value="Our Candidates' Work">Our Candidates' Work (Overview Only - No Visit Link)</option>
                        <option value="Web & Mobile Platform">Web & Mobile Platform</option>
                        <option value="Client Solution">Client Solution</option>
                      </select>
                    </div>

                    {newProject.tag === "Our Candidates' Work" ? (
                      <div className="admin-form-field" style={{ gridColumn: 'span 2' }}>
                        <div style={{
                          background: 'rgba(245, 158, 11, 0.08)',
                          border: '1px dashed rgba(245, 158, 11, 0.35)',
                          borderRadius: '10px',
                          padding: '12px 16px',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '10px',
                          color: '#b45309',
                          fontSize: '0.85rem'
                        }}>
                          <Sparkles size={18} style={{ color: '#d97706', flexShrink: 0 }} />
                          <span>
                            <strong>Our Candidates' Work:</strong> Visit Page URL is omitted. On the website portfolio, only the <strong>"Project Overview"</strong> button will be displayed.
                          </span>
                        </div>
                      </div>
                    ) : (
                      <div className="admin-form-field">
                        <label className="admin-form-label">Live Platform / Demo URL (Optional)</label>
                        <input
                          type="url"
                          placeholder="https://..."
                          value={newProject.demoUrl}
                          onChange={(e) => setNewProject({ ...newProject, demoUrl: e.target.value })}
                          className="admin-input"
                        />
                      </div>
                    )}

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Project Media (Upload Picture or Video)</label>
                      <div className="admin-media-type-pills">
                        <button
                          type="button"
                          className={`media-pill-btn ${newProject.mediaType === 'image' ? 'active' : ''}`}
                          onClick={() => setNewProject({ ...newProject, mediaType: 'image' })}
                        >
                          <ImageIcon size={14} />
                          <span>Picture / Screenshot</span>
                        </button>
                        <button
                          type="button"
                          className={`media-pill-btn ${newProject.mediaType === 'video' ? 'active' : ''}`}
                          onClick={() => setNewProject({ ...newProject, mediaType: 'video' })}
                        >
                          <Video size={14} />
                          <span>Video File (MP4/WebM)</span>
                        </button>
                      </div>

                      <div className="admin-file-upload-box">
                        <label className="admin-file-upload-label">
                          <Upload size={18} style={{ color: '#4f46e5' }} />
                          <span>
                            {projectUploading
                              ? 'Uploading to server...'
                              : `Click to Browse & Upload ${newProject.mediaType === 'video' ? 'Video File' : 'Picture File'}`}
                          </span>
                          <input
                            type="file"
                            accept={newProject.mediaType === 'video' ? "video/*" : "image/*"}
                            onChange={handleProjectFileUpload}
                            className="admin-file-hidden-input"
                            disabled={projectUploading}
                          />
                        </label>
                      </div>

                      <div style={{ marginTop: '8px' }}>
                        <input
                          type="url"
                          placeholder={newProject.mediaType === 'video' ? "Or paste Video / Google Drive URL (https://...)" : "Or paste Picture / Google Drive URL (https://...)"}
                          value={newProject.mediaType === 'video' ? newProject.videoUrl : newProject.image}
                          onChange={(e) => {
                            const val = formatMediaUrl(e.target.value, newProject.mediaType);
                            if (newProject.mediaType === 'video') {
                              setNewProject({ ...newProject, videoUrl: val });
                            } else if (activeTab === 'jobs') {
      csvContent += 'ID,Title,Department,Location,Type,Experience,Highlight,Skills,Status,Created At\n';
      jobPostings.forEach(jb => {
        csvContent += [jb.id, esc(jb.title), esc(jb.department), esc(jb.location), esc(jb.type || jb.job_type), esc(jb.experience), esc(jb.highlight), esc((jb.skills || []).join('; ')), esc(jb.status), esc(jb.created_at)].join(',') + '\n';
      });
    } else {
                              setNewProject({ ...newProject, image: val });
                            }
                          }}
                          className="admin-input"
                        />
                      </div>

                      {newProject.videoUrl ? (
                        <div className="admin-media-preview-box">
                          <video src={newProject.videoUrl} controls className="admin-preview-video" />
                          <button
                            type="button"
                            onClick={() => setNewProject({ ...newProject, videoUrl: '' })}
                            className="admin-remove-media-btn"
                            title="Remove Video"
                          >
                            ✕
                          </button>
                        </div>
                      ) : newProject.image ? (
                        <div className="admin-media-preview-box">
                          <img src={newProject.image} alt="Preview" className="admin-preview-img" />
                          <button
                            type="button"
                            onClick={() => setNewProject({ ...newProject, image: '' })}
                            className="admin-remove-media-btn"
                            title="Remove Image"
                          >
                            ✕
                          </button>
                        </div>
                      ) : null}
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Project Description *</label>
                      <textarea
                        required
                        rows="3"
                        placeholder="Describe the problem, architectural approach, and how it impacts end-users..."
                        value={newProject.description}
                        onChange={(e) => setNewProject({ ...newProject, description: e.target.value })}
                        className="admin-textarea"
                      />
                    </div>

                    <div className="admin-form-full">
                      <button type="submit" disabled={projectPosting || projectUploading} className="admin-submit-btn">
                        <PlusCircle size={16} />
                        <span>{projectPosting ? 'Publishing...' : 'Publish Project to Website'}</span>
                      </button>
                    </div>
                  </form>
                </div>

                <div className="admin-table-card">
                  <div className="admin-table-responsive">
                    <table className="admin-data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Project Title & Media</th>
                          <th>Category</th>
                          <th>Feature Tags</th>
                          <th>Live URL</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredProjects.length > 0 ? (
                          filteredProjects.map((p) => (
                            <tr key={p.id}>
                              <td><strong>#{p.id}</strong></td>
                              <td>
                                <div className="candidate-name-cell" style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                                  <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: p.themeColor || '#4f46e5' }} />
                                  {p.title}
                                  {p.videoUrl ? (
                                    <span style={{ fontSize: '0.7rem', background: '#e0e7ff', color: '#4338ca', padding: '1px 6px', borderRadius: '4px' }}>Video</span>
                                  ) : p.image ? (
                                    <span style={{ fontSize: '0.7rem', background: '#ecfdf5', color: '#047857', padding: '1px 6px', borderRadius: '4px' }}>Image</span>
                                  ) : null}
                                </div>
                                <div className="candidate-contact-sub">{p.heading}</div>
                              </td>
                              <td>
                                <span className="admin-badge badge-tech">{p.category}</span>
                                {((p.tag || '').toLowerCase().includes('candidate') || ['TOURIST', 'BOT', 'VIRTUE'].some(k => (p.title || '').toUpperCase().includes(k))) && (
                                  <div style={{ marginTop: '4px' }}>
                                    <span style={{ fontSize: '0.68rem', color: '#d97706', background: 'rgba(245, 158, 11, 0.12)', padding: '1px 6px', borderRadius: '4px', fontWeight: 600 }}>
                                      Candidates' Work
                                    </span>
                                  </div>
                                )}
                              </td>
                              <td>
                                <div style={{ display: 'flex', gap: '4px', flexWrap: 'wrap', maxWidth: '240px' }}>
                                  {(p.tags || []).slice(0, 3).map((t, idx) => (
                                    <span key={idx} style={{ background: '#f1f5f9', padding: '2px 6px', borderRadius: '4px', fontSize: '0.72rem' }}>
                                      {t}
                                    </span>
                                  ))}
                                </div>
                              </td>
                              <td>
                                {p.demoUrl && !((p.tag || '').toLowerCase().includes('candidate') || ['TOURIST', 'BOT', 'VIRTUE'].some(k => (p.title || '').toUpperCase().includes(k))) ? (
                                  <a href={p.demoUrl} target="_blank" rel="noopener noreferrer" style={{ color: '#4f46e5', fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: '4px' }}>
                                    <span>Visit</span>
                                    <ExternalLink size={12} />
                                  </a>
                                ) : (
                                  <span style={{ fontSize: '0.74rem', color: '#d97706', background: 'rgba(245, 158, 11, 0.12)', padding: '2px 8px', borderRadius: '4px', fontWeight: 600, display: 'inline-block' }}>
                                    Overview Only
                                  </span>
                                )}
                              </td>
                              <td>
                                <button
                                  onClick={(e) => handleDeleteProject(p.id, e)}
                                  className="action-pill-btn action-delete"
                                  title="Delete Project"
                                >
                                  <Trash2 size={13} />
                                  <span>Delete</span>
                                </button>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td colSpan="6" style={{ textAlign: 'center', padding: '30px', color: '#64748b' }}>
                              No portfolio projects found. Use the form above to add a project.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 3: EVENTS POSTINGS */}
            {activeTab === 'events' && (
              <div>
                <div className="admin-post-form-card">
                  <div className="admin-form-header">
                    <h4 className="admin-form-title">
                      <PlusCircle size={20} style={{ color: '#4f46e5' }} />
                      <span>Post New Public Event / Workshop</span>
                    </h4>
                    {eventSuccessMsg && (
                      <span className="admin-post-success-msg">
                        <CheckCircle size={16} />
                        {eventSuccessMsg}
                      </span>
                    )}
                  </div>

                  <form onSubmit={handlePostEvent} className="admin-form-grid">
                    <div className="admin-form-field">
                      <label className="admin-form-label">Event Title *</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. AI & Cloud Workshop 2026, Full-Stack Hackathon"
                        value={newEvent.title}
                        onChange={(e) => setNewEvent({ ...newEvent, title: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Tagline</label>
                      <input
                        type="text"
                        placeholder="e.g. Build What's Next in AI & Cloud."
                        value={newEvent.tagline}
                        onChange={(e) => setNewEvent({ ...newEvent, tagline: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Badge / Event Type</label>
                      <select
                        value={newEvent.badge}
                        onChange={(e) => setNewEvent({ ...newEvent, badge: e.target.value })}
                        className="admin-select"
                      >
                        <option value="Interactive">Interactive (Tech Talk)</option>
                        <option value="Hands-On">Hands-On (Workshop)</option>
                        <option value="Competition">Competition (Hackathon)</option>
                        <option value="Career Growth">Career Growth (Industry)</option>
                        <option value="Special Event">Special Cohort</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Event Date / Schedule</label>
                      <input
                        type="text"
                        placeholder="e.g. Saturday, October 24, 2026 or Bi-Weekly"
                        value={newEvent.event_date}
                        onChange={(e) => setNewEvent({ ...newEvent, event_date: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Venue / Location</label>
                      <input
                        type="text"
                        placeholder="e.g. Wingroo Innovation Hub, Coimbatore & Live Stream"
                        value={newEvent.location}
                        onChange={(e) => setNewEvent({ ...newEvent, location: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Event Poster Image (Upload or Paste URL)</label>
                      <div className="admin-file-upload-box">
                        <label className="admin-file-upload-label">
                          <Upload size={18} style={{ color: '#4f46e5' }} />
                          <span>{eventUploading ? 'Uploading poster...' : 'Click to Upload Event Poster Image (PNG, JPG, WebP)'}</span>
                          <input
                            type="file"
                            accept="image/*"
                            onChange={handleEventPosterUpload}
                            className="admin-file-hidden-input"
                            disabled={eventUploading}
                          />
                        </label>
                      </div>

                      <div style={{ marginTop: '8px' }}>
                        <input
                          type="url"
                          placeholder="Or paste Poster Image / Google Drive URL (https://...)"
                          value={newEvent.poster_url}
                          onChange={(e) => setNewEvent({ ...newEvent, poster_url: formatMediaUrl(e.target.value, 'image') })}
                          className="admin-input"
                        />
                      </div>

                      {newEvent.poster_url && (
                        <div className="admin-media-preview-box">
                          <img src={newEvent.poster_url} alt="Poster Preview" className="admin-preview-img" />
                          <button
                            type="button"
                            onClick={() => setNewEvent({ ...newEvent, poster_url: '' })}
                            className="admin-remove-media-btn"
                            title="Remove Poster"
                          >
                            ✕
                          </button>
                        </div>
                      )}
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Event Description *</label>
                      <textarea
                        required
                        rows="3"
                        placeholder="Detailed overview of what participants will learn, build, or experience..."
                        value={newEvent.description}
                        onChange={(e) => setNewEvent({ ...newEvent, description: e.target.value })}
                        className="admin-textarea"
                      />
                    </div>

                    <div className="admin-form-full">
                      <button type="submit" disabled={eventPosting || eventUploading} className="admin-submit-btn">
                        <PlusCircle size={16} />
                        <span>{eventPosting ? 'Publishing...' : 'Publish Event to Website'}</span>
                      </button>
                    </div>
                  </form>
                </div>

                <div className="admin-table-card">
                  <div className="admin-table-responsive">
                    <table className="admin-data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Event Title & Poster</th>
                          <th>Badge</th>
                          <th>Date / Schedule</th>
                          <th>Location</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredEvents.length > 0 ? (
                          filteredEvents.map((ev) => (
                            <tr key={ev.id}>
                              <td><strong>#{ev.id}</strong></td>
                              <td>
                                <div className="candidate-name-cell" style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                                  {ev.poster_url ? (
                                    <img src={ev.poster_url} alt="" style={{ width: '36px', height: '36px', borderRadius: '6px', objectFit: 'cover' }} />
                                  ) : null}
                                  <div>
                                    <div>{ev.title}</div>
                                    <div className="candidate-contact-sub">{ev.tagline}</div>
                                  </div>
                                </div>
                              </td>
                              <td>
                                <span className="admin-badge badge-intern">{ev.badge}</span>
                              </td>
                              <td style={{ fontSize: '0.85rem' }}>{ev.event_date}</td>
                              <td style={{ fontSize: '0.82rem', color: '#64748b' }}>{ev.location}</td>
                              <td>
                                <button
                                  onClick={(e) => handleDeleteEvent(ev.id, e)}
                                  className="action-pill-btn action-delete"
                                  title="Delete Event"
                                >
                                  <Trash2 size={13} />
                                  <span>Delete</span>
                                </button>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td colSpan="6" style={{ textAlign: 'center', padding: '30px', color: '#64748b' }}>
                              No events found. Use the form above to add an event.
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 4: COLLEGE INTERNSHIP POSTINGS */}
            {activeTab === 'college_internships' && (
              <div className="admin-tab-content">
                <div className="admin-form-card">
                  <div className="admin-form-header">
                    <div className="admin-form-icon-wrap" style={{ background: '#ecfdf5', color: '#059669' }}>
                      <GraduationCap size={20} />
                    </div>
                    <div>
                      <h4 className="admin-form-title">Post New College Internship / Cohort Program</h4>
                      <p className="admin-form-subtitle">
                        Publish live internship cohorts directly to the College Internship section on the website. Students will be able to see the poster, timetable, scholarship tier, and apply instantly.
                      </p>
                    </div>
                  </div>

                  {collegeInternshipSuccessMsg && (
                    <div className="admin-success-toast">
                      <CheckCircle size={16} />
                      <span>{collegeInternshipSuccessMsg}</span>
                    </div>
                  )}

                  <form onSubmit={handlePostCollegeInternship} className="admin-form-grid">
                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Internship Cohort Title *</label>
                      <input
                        required
                        type="text"
                        placeholder="e.g. Full Stack Web & Cloud Cohort (15–20 Days) or Winter AI Fellowship"
                        value={newCollegeInternship.title}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, title: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Technology Domain *</label>
                      <select
                        value={newCollegeInternship.domain}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, domain: e.target.value })}
                        className="admin-select"
                      >
                        <option value="Full Stack Development">Full Stack Development</option>
                        <option value="Web Development">Web Development</option>
                        <option value="Python Development">Python Development</option>
                        <option value="Java Development">Java Development</option>
                        <option value="AI & Machine Learning">AI & Machine Learning</option>
                        <option value="Mobile App Development">Mobile App Development</option>
                        <option value="UI/UX Design">UI/UX Design</option>
                        <option value="Cloud & DevOps">Cloud & DevOps</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Program Type</label>
                      <select
                        value={newCollegeInternship.internship_type}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, internship_type: e.target.value })}
                        className="admin-select"
                      >
                        <option value="College Internship">College Internship (Academic)</option>
                        <option value="Live Project Internship">Live Project Internship (Production)</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Duration</label>
                      <input
                        type="text"
                        placeholder="e.g. 15 – 20 Days or 30 Days"
                        value={newCollegeInternship.duration}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, duration: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Badge / Highlight</label>
                      <select
                        value={newCollegeInternship.badge}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, badge: e.target.value })}
                        className="admin-select"
                      >
                        <option value="Enrolling Now">Enrolling Now</option>
                        <option value="Up to 100% Scholarship">Up to 100% Scholarship</option>
                        <option value="Fast-Track Cohort">Fast-Track Cohort</option>
                        <option value="Limited Seats">Limited Seats</option>
                        <option value="Popular Choice">Popular Choice</option>
                        <option value="Weekend Batch">Weekend Batch</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Delivery Mode</label>
                      <input
                        type="text"
                        placeholder="e.g. Hybrid (Coimbatore / Virtual) or Offline Campus"
                        value={newCollegeInternship.mode}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, mode: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Scholarship / Fee Waiver</label>
                      <input
                        type="text"
                        placeholder="e.g. Up to 100% Fee Waiver or 50% Merit Grant"
                        value={newCollegeInternship.stipend_or_scholarship}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, stipend_or_scholarship: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Timetable Schedule Hours</label>
                      <input
                        type="text"
                        placeholder="e.g. Mon – Fri (09:30 AM – 04:30 PM): Morning Lecture + Afternoon Lab"
                        value={newCollegeInternship.schedule_info}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, schedule_info: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Internship Poster / Banner Image (Upload or Paste URL)</label>
                      <div className="admin-file-upload-box">
                        <label className="admin-file-upload-label">
                          <Upload size={18} style={{ color: '#059669' }} />
                          <span>{collegeInternshipUploading ? 'Uploading poster...' : 'Click to Upload Internship Poster (PNG, JPG, WebP)'}</span>
                          <input
                            type="file"
                            accept="image/*"
                            onChange={handleCollegeInternshipPosterUpload}
                            className="admin-file-hidden-input"
                            disabled={collegeInternshipUploading}
                          />
                        </label>
                      </div>

                      <div style={{ marginTop: '8px' }}>
                        <input
                          type="url"
                          placeholder="Or paste Poster Image / Google Drive URL (https://...)"
                          value={newCollegeInternship.poster_url}
                          onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, poster_url: formatMediaUrl(e.target.value, 'image') })}
                          className="admin-input"
                        />
                      </div>

                      {newCollegeInternship.poster_url && (
                        <div className="admin-media-preview-box">
                          <img src={newCollegeInternship.poster_url} alt="Poster Preview" className="admin-preview-img" />
                          <button
                            type="button"
                            onClick={() => setNewCollegeInternship({ ...newCollegeInternship, poster_url: '' })}
                            className="admin-remove-media-btn"
                            title="Remove Poster"
                          >
                            ✕
                          </button>
                        </div>
                      )}
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Program Overview & Description *</label>
                      <textarea
                        required
                        rows="3"
                        placeholder="Clear overview of what students will learn, hands-on tasks, and real-world tools..."
                        value={newCollegeInternship.description}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, description: e.target.value })}
                        className="admin-textarea"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Key Highlights / Syllabus Topics (Comma-separated)</label>
                      <input
                        type="text"
                        placeholder="e.g. React 19 Component Architecture, RESTful APIs, MySQL Database, Cloud Deployment, Verified Certificate & GitHub Proof"
                        value={newCollegeInternship.highlights}
                        onChange={(e) => setNewCollegeInternship({ ...newCollegeInternship, highlights: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-full">
                      <button type="submit" disabled={collegeInternshipPosting || collegeInternshipUploading} className="admin-submit-btn" style={{ background: '#059669' }}>
                        <PlusCircle size={16} />
                        <span>{collegeInternshipPosting ? 'Publishing...' : 'Publish College Internship to Website'}</span>
                      </button>
                    </div>
                  </form>
                </div>

                <div className="admin-table-card">
                  <div className="admin-table-header-row" style={{ padding: '16px 20px', borderBottom: '1px solid #e2e8f0', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <h4 style={{ margin: 0, fontSize: '1rem', fontWeight: 700, color: '#1e293b' }}>
                      Active College Internship Postings ({collegeInternships.length})
                    </h4>
                    <span style={{ fontSize: '0.8rem', color: '#64748b' }}>
                      These appear live on the public College Internship page
                    </span>
                  </div>

                  <div className="admin-table-responsive">
                    <table className="admin-data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Cohort Title & Poster</th>
                          <th>Domain & Type</th>
                          <th>Duration & Mode</th>
                          <th>Badge</th>
                          <th>Scholarship</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredCollegeInternships.length > 0 ? (
                          filteredCollegeInternships.map((ci) => (
                            <tr key={ci.id}>
                              <td><strong>#{ci.id}</strong></td>
                              <td>
                                <div className="candidate-name-cell" style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                                  {ci.poster_url ? (
                                    <img src={ci.poster_url} alt="" style={{ width: '42px', height: '42px', borderRadius: '8px', objectFit: 'cover' }} />
                                  ) : (
                                    <div style={{ width: '42px', height: '42px', borderRadius: '8px', background: '#ecfdf5', color: '#059669', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                                      <GraduationCap size={20} />
                                    </div>
                                  )}
                                  <div>
                                    <div style={{ fontWeight: 600, color: '#0f172a' }}>{ci.title}</div>
                                    <div className="candidate-contact-sub">{ci.schedule_info}</div>
                                  </div>
                                </div>
                              </td>
                              <td>
                                <div style={{ fontWeight: 500, color: '#4f46e5' }}>{ci.domain}</div>
                                <div style={{ fontSize: '0.75rem', color: '#64748b' }}>{ci.internship_type}</div>
                              </td>
                              <td>
                                <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>{ci.duration}</div>
                                <div style={{ fontSize: '0.78rem', color: '#64748b' }}>{ci.mode}</div>
                              </td>
                              <td>
                                <span className="admin-badge" style={{ background: '#ecfdf5', color: '#059669', border: '1px solid rgba(5, 150, 105, 0.2)' }}>
                                  {ci.badge}
                                </span>
                              </td>
                              <td style={{ fontSize: '0.82rem', color: '#0284c7', fontWeight: 500 }}>
                                {ci.stipend_or_scholarship}
                              </td>
                              <td>
                                <button
                                  onClick={(e) => handleDeleteCollegeInternship(ci.id, e)}
                                  className="action-pill-btn action-delete"
                                  title="Delete College Internship Posting"
                                >
                                  <Trash2 size={13} />
                                  <span>Delete</span>
                                </button>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td colSpan="7" style={{ textAlign: 'center', padding: '30px', color: '#64748b' }}>
                              No college internships found. Use the form above to post a new cohort!
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 5: JOB POSTINGS (CAREERS SECTION) */}
            {activeTab === 'jobs' && (
              <div>
                <div id="admin-job-posting-form" className="admin-post-form-card">
                  <div className="admin-form-header">
                    <h4 className="admin-form-title">
                      <Briefcase size={20} style={{ color: '#2563eb' }} />
                      <span>
                        {editingJobId !== null
                          ? `Edit Job Opening #${editingJobId}`
                          : 'Post New Job Opening (Appears in Website Careers Section)'}
                      </span>
                    </h4>
                    {jobPostingSuccessMsg && (
                      <span className="admin-post-success-msg">
                        <CheckCircle size={16} />
                        {jobPostingSuccessMsg}
                      </span>
                    )}
                  </div>

                  <form onSubmit={handlePostJob} className="admin-form-grid">
                    <div className="admin-form-field">
                      <label className="admin-form-label">Job Title *</label>
                      <input
                        type="text"
                        required
                        placeholder="e.g. Full-Stack AI Engineer"
                        value={newJobPosting.title}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, title: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Department</label>
                      <input
                        type="text"
                        placeholder="e.g. Engineering & Innovation"
                        value={newJobPosting.department}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, department: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Location</label>
                      <input
                        type="text"
                        placeholder="e.g. Coimbatore / Hybrid"
                        value={newJobPosting.location}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, location: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Job Type</label>
                      <select
                        value={newJobPosting.job_type}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, job_type: e.target.value })}
                        className="admin-input"
                      >
                        <option value="Full-Time">Full-Time</option>
                        <option value="Part-Time">Part-Time</option>
                        <option value="Contract">Contract</option>
                        <option value="Internship-to-Hire">Internship-to-Hire</option>
                      </select>
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Experience Required</label>
                      <input
                        type="text"
                        placeholder="e.g. 0 – 2 Years / Freshers Welcome"
                        value={newJobPosting.experience}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, experience: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field">
                      <label className="admin-form-label">Highlight Badge</label>
                      <input
                        type="text"
                        placeholder="e.g. Work on live 72h MVPs & Agentic AI"
                        value={newJobPosting.highlight}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, highlight: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Required Skills (Comma-separated)</label>
                      <input
                        type="text"
                        placeholder="e.g. React, Python, FastAPI, LangChain, Tailwind CSS"
                        value={newJobPosting.skills}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, skills: e.target.value })}
                        className="admin-input"
                      />
                    </div>

                    <div className="admin-form-field admin-form-full">
                      <label className="admin-form-label">Job Description *</label>
                      <textarea
                        required
                        rows="3"
                        placeholder="Describe responsibilities, tech stack, and what the candidate will build..."
                        value={newJobPosting.description}
                        onChange={(e) => setNewJobPosting({ ...newJobPosting, description: e.target.value })}
                        className="admin-textarea"
                      />
                    </div>

                    <div className="admin-form-full" style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                      <button type="submit" disabled={jobPostingBusy} className="admin-submit-btn">
                        <PlusCircle size={16} />
                        <span>
                          {jobPostingBusy
                            ? (editingJobId !== null ? 'Saving...' : 'Publishing...')
                            : (editingJobId !== null ? 'Save Job Changes' : 'Publish Job to Careers')}
                        </span>
                      </button>
                      {editingJobId !== null && (
                        <button
                          type="button"
                          onClick={resetJobForm}
                          className="admin-refresh-pill-btn"
                        >
                          Cancel Edit
                        </button>
                      )}
                    </div>
                  </form>
                </div>

                <div className="admin-table-card">
                  <div className="admin-table-responsive">
                    <table className="admin-data-table">
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>Job Role & Department</th>
                          <th>Location & Type</th>
                          <th>Experience</th>
                          <th>Skills</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {filteredJobPostings.length > 0 ? (
                          filteredJobPostings.map((jb) => (
                            <tr key={jb.id}>
                              <td><strong>#{jb.id}</strong></td>
                              <td>
                                <div className="candidate-name-cell">{jb.title}</div>
                                <div className="candidate-contact-sub">{jb.department}</div>
                                {jb.highlight && (
                                  <span className="admin-badge" style={{ background: '#eff6ff', color: '#2563eb', marginTop: '4px', display: 'inline-block' }}>
                                    {jb.highlight}
                                  </span>
                                )}
                              </td>
                              <td>
                                <div style={{ fontSize: '0.85rem', fontWeight: 600 }}>{jb.location}</div>
                                <div style={{ fontSize: '0.78rem', color: '#64748b' }}>{jb.type || jb.job_type}</div>
                              </td>
                              <td style={{ fontSize: '0.84rem', color: '#334155' }}>{jb.experience}</td>
                              <td style={{ fontSize: '0.8rem', color: '#4f46e5', maxWidth: '220px' }}>
                                {(jb.skills || []).join(', ') || '—'}
                              </td>
                              <td>
                                <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                                  <button
                                    type="button"
                                    onClick={() => handleEditJob(jb)}
                                    className="action-pill-btn"
                                    style={{ background: '#eff6ff', color: '#2563eb', borderColor: 'rgba(37, 99, 235, 0.25)' }}
                                    title="Edit Job Posting"
                                  >
                                    <Pencil size={13} />
                                    <span>Edit</span>
                                  </button>
                                  <button
                                    onClick={(e) => handleDeleteJob(jb.id, e)}
                                    className="action-pill-btn action-delete"
                                    title="Delete Job Posting"
                                  >
                                    <Trash2 size={13} />
                                    <span>Delete</span>
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))
                        ) : (
                          <tr>
                            <td colSpan="6" style={{ textAlign: 'center', padding: '30px', color: '#64748b' }}>
                              No job postings found. Use the form above to post a new job opening!
                            </td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
