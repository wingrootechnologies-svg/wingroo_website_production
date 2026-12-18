import React, { useState, useEffect } from 'react';
import { Images, Sparkles, X } from 'lucide-react';
import { API_BASE_URL } from '../config/api';
import './PhotoGallery.css';

const DEFAULT_SHOWCASE_PHOTOS = [
  {
    id: 'default-1',
    title: 'Wingroo Engineering & Internship Team',
    caption: 'Collaborating on production software, AI tools, and live cohort projects.',
    image_url: '/images/wingroo-internship-team.jpg',
  },
  {
    id: 'default-2',
    title: 'Hands-On Mentorship & Technical Labs',
    caption: 'Industry-guided code reviews, architecture sessions, and practical sprints.',
    image_url: '/images/internship-students-mentorship.jpg',
  },
  {
    id: 'default-3',
    title: 'Wingroo Innovation & Work Culture',
    caption: 'Where aspiring developers and engineers build scalable digital products together.',
    image_url: '/images/wingroo-careers-culture.jpg',
  },
];

function resolvePhotoUrl(rawUrl) {
  const url = String(rawUrl || '').trim();
  if (!url) return '';
  if (API_BASE_URL && url.startsWith('/uploads/')) {
    return `${API_BASE_URL}${url}`;
  }
  return url;
}

function buildMarqueeTracks(items) {
  if (!items.length) return [];
  const halfTrack = [];
  while (halfTrack.length < 6) {
    for (const item of items) {
      halfTrack.push(item);
      if (halfTrack.length >= 6 && halfTrack.length % items.length === 0) break;
    }
    if (halfTrack.length >= 12) break;
  }
  return [...halfTrack, ...halfTrack];
}

export default function PhotoGallery() {
  const [photos, setPhotos] = useState([]);
  const [lightboxPhoto, setLightboxPhoto] = useState(null);

  const fetchPhotos = () => {
    fetch(`${API_BASE_URL}/api/gallery-photos`)
      .then((res) => res.json())
      .then((data) => {
        if (data?.success && Array.isArray(data.photos)) {
          setPhotos(data.photos);
        }
      })
      .catch(() => {});
  };

  useEffect(() => {
    fetchPhotos();
    window.addEventListener('wingroo_data_changed', fetchPhotos);
    return () => window.removeEventListener('wingroo_data_changed', fetchPhotos);
  }, []);

  useEffect(() => {
    if (!lightboxPhoto) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setLightboxPhoto(null);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [lightboxPhoto]);

  const activeItems = photos.length > 0 ? photos : DEFAULT_SHOWCASE_PHOTOS;
  const trackItems = buildMarqueeTracks(activeItems);
  const durationSec = Math.max(24, Math.round((trackItems.length / 2) * 5.5));

  return (
    <section id="gallery" className="photo-gallery-section">
      <div className="container">
        <div className="section-header text-center">
          <div className="section-tag">
            <span className="dot" />
            <span>Campus &amp; Innovation Moments</span>
          </div>
          <h2 className="section-title">Life &amp; Highlights at Wingroo</h2>
          <p className="section-desc">
            A live glimpse into our technical workshops, internship cohorts, live engineering labs, and collaborative moments.
          </p>
        </div>
      </div>

      <div className="gallery-marquee-viewport" aria-label="Wingroo photo showcase">
        <div
          className="gallery-marquee-track"
          style={{ animationDuration: `${durationSec}s` }}
        >
          {trackItems.map((item, idx) => {
            const imgSrc = resolvePhotoUrl(item.image_url);
            const titleText = item.title || 'Wingroo Highlight';
            const captionText = item.caption || '';
            return (
              <button
                key={`${item.id}-${idx}`}
                type="button"
                className="gallery-slide-card"
                onClick={() => setLightboxPhoto({ ...item, resolvedUrl: imgSrc })}
                title={titleText}
              >
                <div className="gallery-slide-img-wrap">
                  <img
                    src={imgSrc}
                    alt={titleText}
                    loading="lazy"
                    className="gallery-slide-img"
                  />
                  <div className="gallery-slide-overlay">
                    <span className="gallery-slide-pill">
                      <Sparkles size={12} />
                      <span>Wingroo Showcase</span>
                    </span>
                  </div>
                </div>
                {(item.title || item.caption) && (
                  <div className="gallery-slide-meta">
                    <h3 className="gallery-slide-title">{titleText}</h3>
                    {captionText && <p className="gallery-slide-caption">{captionText}</p>}
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {lightboxPhoto && (
        <div className="gallery-lightbox-backdrop" onClick={() => setLightboxPhoto(null)}>
          <div className="gallery-lightbox-card" onClick={(e) => e.stopPropagation()}>
            <button
              type="button"
              className="gallery-lightbox-close"
              onClick={() => setLightboxPhoto(null)}
              aria-label="Close preview"
            >
              <X size={18} />
            </button>
            <img
              src={lightboxPhoto.resolvedUrl}
              alt={lightboxPhoto.title || 'Wingroo Highlight'}
              className="gallery-lightbox-img"
            />
            {(lightboxPhoto.title || lightboxPhoto.caption) && (
              <div className="gallery-lightbox-info">
                <div className="gallery-lightbox-badge">
                  <Images size={14} />
                  <span>Wingroo Photo Showcase</span>
                </div>
                <h4>{lightboxPhoto.title || 'Wingroo Highlight'}</h4>
                {lightboxPhoto.caption && <p>{lightboxPhoto.caption}</p>}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
