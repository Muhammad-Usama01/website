"""
generate.py — Professional business website generator
Produces a fully responsive, modern HTML/CSS/JS website.
Optionally uses OpenAI API for AI-enhanced content generation.
Multi-page: index.html + about.html + gallery.html
Gallery supports uploaded images + Google image import.
"""

import os
import shutil
import requests
import urllib.parse
from typing import Optional, Callable
from utils import ensure_dir, write_text_file


# ─────────────────────────────────────────────────────────────────
#  Main Generator Class
# ─────────────────────────────────────────────────────────────────

class WebsiteGenerator:
    """
    Generates a complete multi-page business website.

    Parameters
    ----------
    data : dict  — all form fields (see gui.py for keys)
    output_dir : str — root folder for the generated site
    logo_path : str | None — local path to uploaded logo image
    gallery_images : list[str] — local paths to gallery images
    progress_callback : callable — receives log string messages
    openai_api_key : str | None — if provided, AI content is used
    """

    def __init__(
        self,
        data: dict,
        output_dir: str,
        logo_path: Optional[str] = None,
        gallery_images: Optional[list] = None,
        progress_callback: Optional[Callable[[str], None]] = None,
        openai_api_key: Optional[str] = None,
    ):
        self.data           = data
        self.output_dir     = output_dir
        self.logo_path      = logo_path
        self.gallery_images = gallery_images or []
        self.log            = progress_callback or print
        self.openai_key     = openai_api_key
        self.img_dir        = ensure_dir(os.path.join(output_dir, "images"))
        self.gallery_dir    = ensure_dir(os.path.join(output_dir, "images", "gallery"))

    # ─────────────────────────────────────────
    #  Public entry point
    # ─────────────────────────────────────────

    def generate(self) -> str:
        """Build the website. Returns path to index.html."""
        self.log("🎨  Generating website structure …")

        logo_filename = self._copy_logo()
        gallery_filenames = self._copy_gallery_images()

        description = self.data.get("description", "")
        services_raw = self.data.get("services", "")
        if self.openai_key:
            self.log("🤖  Requesting AI content from OpenAI …")
            description, services_raw = self._ai_enrich(description, services_raw)

        services = [s.strip() for s in services_raw.splitlines() if s.strip()]
        theme = self._resolve_theme()

        self.log("📝  Writing index.html …")
        html = self._build_index_html(logo_filename, services, theme, description, gallery_filenames)
        write_text_file(os.path.join(self.output_dir, "index.html"), html)

        self.log("📝  Writing about.html …")
        about_html = self._build_about_html(logo_filename, services, theme, description)
        write_text_file(os.path.join(self.output_dir, "about.html"), about_html)

        self.log("📝  Writing gallery.html …")
        gallery_html = self._build_gallery_html(logo_filename, theme, gallery_filenames)
        write_text_file(os.path.join(self.output_dir, "gallery.html"), gallery_html)

        self.log("🖌️   Writing CSS …")
        css = self._build_css(theme)
        write_text_file(os.path.join(self.output_dir, "style.css"), css)

        self.log("⚙️   Writing JS …")
        js = self._build_js()
        write_text_file(os.path.join(self.output_dir, "script.js"), js)

        self.log(f"✅  Website generated → {self.output_dir}")
        return os.path.join(self.output_dir, "index.html")

    # ─────────────────────────────────────────
    #  Helpers
    # ─────────────────────────────────────────

    def _copy_logo(self) -> Optional[str]:
        if self.logo_path and os.path.isfile(self.logo_path):
            ext = os.path.splitext(self.logo_path)[1]
            dest = os.path.join(self.img_dir, f"logo{ext}")
            shutil.copy2(self.logo_path, dest)
            return f"images/logo{ext}"
        return None

    def _copy_gallery_images(self) -> list:
        """Copy gallery images to gallery dir, return list of relative paths."""
        filenames = []
        for i, path in enumerate(self.gallery_images):
            if os.path.isfile(path):
                ext = os.path.splitext(path)[1].lower() or ".jpg"
                dest_name = f"gallery_{i+1:02d}{ext}"
                dest = os.path.join(self.gallery_dir, dest_name)
                shutil.copy2(path, dest)
                filenames.append(f"images/gallery/{dest_name}")
                self.log(f"  🖼️  Gallery image {i+1}: {dest_name}")
        return filenames

    def _resolve_theme(self) -> dict:
        """Map a user color name to CSS hex values."""
        presets = {
            "blue":   {"primary": "#1A56DB", "secondary": "#1E429F", "accent": "#76A9FA"},
            "green":  {"primary": "#057A55", "secondary": "#046C4E", "accent": "#31C48D"},
            "red":    {"primary": "#C81E1E", "secondary": "#9B1C1C", "accent": "#F98080"},
            "purple": {"primary": "#6C2BD9", "secondary": "#5521B5", "accent": "#AC94FA"},
            "teal":   {"primary": "#0694A2", "secondary": "#036672", "accent": "#7EDCE2"},
            "orange": {"primary": "#D03801", "secondary": "#B43403", "accent": "#FDBA8C"},
            "gold":   {"primary": "#B7791F", "secondary": "#92600A", "accent": "#FAF089"},
            "navy":   {"primary": "#1E3A5F", "secondary": "#162D47", "accent": "#63B3ED"},
        }
        raw = self.data.get("color_theme", "blue").lower().strip()
        if raw.startswith("#") and len(raw) in (4, 7):
            return {"primary": raw, "secondary": raw, "accent": "#ffffff"}
        return presets.get(raw, presets["blue"])

    def _ai_enrich(self, description: str, services_raw: str):
        """Call OpenAI to enhance description and services copy."""
        try:
            import openai
            client = openai.OpenAI(api_key=self.openai_key)
            prompt = (
                f"Business name: {self.data.get('business_name','')}\n"
                f"Type: {self.data.get('business_type','')}\n"
                f"Description: {description}\n"
                f"Services: {services_raw}\n\n"
                "Rewrite the description (2 sentences, engaging, professional) "
                "and the services list (one service per line, max 6). "
                "Return exactly:\nDESCRIPTION: <text>\nSERVICES:\n<list>"
            )
            resp = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=300,
            )
            text = resp.choices[0].message.content
            lines = text.splitlines()
            new_desc = description
            new_svc  = services_raw
            desc_start = next((i for i, l in enumerate(lines) if "DESCRIPTION:" in l), None)
            svc_start  = next((i for i, l in enumerate(lines) if "SERVICES:"    in l), None)
            if desc_start is not None:
                new_desc = lines[desc_start].replace("DESCRIPTION:", "").strip()
            if svc_start is not None:
                new_svc = "\n".join(lines[svc_start + 1:]).strip()
            return new_desc, new_svc
        except Exception as e:
            self.log(f"  ⚠️  AI enrichment skipped: {e}")
            return description, services_raw

    # ─────────────────────────────────────────
    #  Shared nav / footer helpers
    # ─────────────────────────────────────────

    def _nav_html(self, logo_filename, active="home") -> str:
        d = self.data
        name    = d.get("business_name", "My Business")
        phone   = d.get("phone", "")
        call_link = f"tel:{phone}" if phone else "#"

        logo_html = (
            f'<img src="{logo_filename}" alt="{name} Logo" class="logo-img">'
            if logo_filename else f'<span class="logo-text">{name}</span>'
        )
        # adjust relative paths for about/gallery pages
        prefix = ""

        def active_cls(page):
            return ' class="active-link"' if active == page else ""

        return f"""  <nav class="navbar" id="navbar">
    <div class="container nav-inner">
      <a href="index.html" class="brand">{logo_html}</a>
      <button class="hamburger" id="hamburger" aria-label="Menu">
        <span></span><span></span><span></span>
      </button>
      <ul class="nav-links" id="navLinks">
        <li><a href="index.html"{active_cls("home")}>Home</a></li>
        <li><a href="about.html"{active_cls("about")}>About</a></li>
        <li><a href="index.html#services">Services</a></li>
        <li><a href="gallery.html"{active_cls("gallery")}>Gallery</a></li>
        <li><a href="index.html#testimonials">Testimonials</a></li>
        <li><a href="index.html#contact">Contact</a></li>
        {'<li><a href="' + call_link + '" class="nav-cta">Call Us</a></li>' if phone else ''}
      </ul>
    </div>
  </nav>"""

    def _footer_html(self) -> str:
        d = self.data
        name    = d.get("business_name", "My Business")
        address = d.get("address", "")
        phone   = d.get("phone", "")
        email   = d.get("email", "")
        wa      = d.get("whatsapp", "").replace("+", "").replace(" ", "")
        wa_link = f"https://wa.me/{wa}" if wa else "#"

        return f"""  <footer class="footer">
    <div class="container footer-inner">
      <div class="footer-grid">
        <div class="footer-brand">
          <h3>{name}</h3>
          <p>Delivering excellence in every project we undertake.</p>
        </div>
        <div class="footer-links">
          <h4>Quick Links</h4>
          <ul>
            <li><a href="index.html">Home</a></li>
            <li><a href="about.html">About Us</a></li>
            <li><a href="gallery.html">Gallery</a></li>
            <li><a href="index.html#contact">Contact</a></li>
          </ul>
        </div>
        <div class="footer-contact">
          <h4>Contact</h4>
          {'<p>📞 ' + phone + '</p>' if phone else ''}
          {'<p>✉️ ' + email + '</p>' if email else ''}
          {'<p>📍 ' + address + '</p>' if address else ''}
          {'<p><a href="' + wa_link + '" target="_blank">💬 WhatsApp Us</a></p>' if wa else ''}
        </div>
      </div>
      <div class="footer-bottom">
        <p>© 2024 <strong>{name}</strong>. All Rights Reserved.</p>
        <p class="footer-credit">Website by <strong>ServingSol</strong></p>
      </div>
    </div>
  </footer>"""

    # ─────────────────────────────────────────
    #  INDEX HTML
    # ─────────────────────────────────────────

    def _build_index_html(self, logo_filename, services, theme, description, gallery_filenames) -> str:
        d = self.data
        name       = d.get("business_name", "My Business")
        btype      = d.get("business_type", "")
        phone      = d.get("phone", "")
        whatsapp   = d.get("whatsapp", "").replace("+", "").replace(" ", "")
        email      = d.get("email", "")
        address    = d.get("address", "")
        wa_link    = f"https://wa.me/{whatsapp}" if whatsapp else "#"
        ai_widget_html = self._build_ai_widget()
        call_link  = f"tel:{phone}" if phone else "#"

        services_cards = ""
        icons = ["🌟","🚀","💡","🔧","📊","🎯","✅","🏆"]
        for i, svc in enumerate(services[:8]):
            icon = icons[i % len(icons)]
            services_cards += f"""
            <div class="service-card" data-aos>
                <div class="service-icon">{icon}</div>
                <h3>{svc}</h3>
                <p>We deliver top-quality {svc.lower()} tailored to your unique needs and goals.</p>
            </div>"""

        maps_embed = (
            f'<iframe src="https://maps.google.com/maps?q={address.replace(" ","+")}+&output=embed" '
            f'class="map-iframe" allowfullscreen loading="lazy"></iframe>'
            if address else ""
        )

        # Gallery preview (up to 4)
        gallery_preview = ""
        if gallery_filenames:
            gallery_preview = """
  <!-- ══════════ GALLERY PREVIEW ══════════ -->
  <section class="gallery-preview section" id="gallery">
    <div class="container">
      <div class="section-header" data-aos>
        <span class="section-label">Our Work</span>
        <h2>Photo <em>Gallery</em></h2>
        <p>A glimpse into our work and achievements.</p>
      </div>
      <div class="gallery-grid">"""
            for img in gallery_filenames[:4]:
                gallery_preview += f'\n        <div class="gallery-item" data-aos><img src="{img}" alt="Gallery" loading="lazy"/></div>'
            gallery_preview += f"""
      </div>
      <div style="text-align:center;margin-top:2rem;">
        <a href="gallery.html" class="btn btn-primary">View Full Gallery →</a>
      </div>
    </div>
  </section>"""

        nav = self._nav_html(logo_filename, active="home")
        footer = self._footer_html()

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <meta name="description" content="{description}"/>
  <meta name="keywords" content="{name}, {btype}, {', '.join(services[:4])}"/>
  <meta property="og:title"       content="{name}"/>
  <meta property="og:description" content="{description}"/>
  <meta property="og:type"        content="website"/>
  <title>{name} — {btype}</title>
  <link rel="stylesheet" href="style.css"/>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet"/>
</head>
<body>

{nav}

  <!-- ══════════ HERO ══════════ -->
  <section class="hero" id="hero">
    <div class="hero-bg"></div>
    <div class="container hero-content">
      <p class="hero-tag">{btype}</p>
      <h1 class="hero-title">{name}</h1>
      <p class="hero-sub">{description}</p>
      <div class="hero-btns">
        <a href="#services"  class="btn btn-primary">Our Services</a>
        <a href="about.html" class="btn btn-outline">About Us</a>
        <a href="#contact"   class="btn btn-outline">Get In Touch</a>
      </div>
      {'<a href="' + call_link + '" class="hero-phone">📞 ' + phone + '</a>' if phone else ''}
    </div>
    <div class="hero-scroll-hint">↓</div>
  </section>

  <!-- ══════════ ABOUT TEASER ══════════ -->
  <section class="about section" id="about">
    <div class="container about-grid">
      <div class="about-text" data-aos>
        <span class="section-label">Who We Are</span>
        <h2>Committed to <em>Excellence</em></h2>
        <p>{description}</p>
        <p>With years of hands-on experience in {btype}, we bring expertise,
           integrity, and a client-first mindset to everything we do.</p>
        <a href="about.html" class="btn btn-primary">Learn More About Us →</a>
      </div>
      <div class="about-visual" data-aos>
        <div class="about-card">
          <div class="stat"><span class="stat-num" data-target="500">0</span>+<p>Happy Clients</p></div>
          <div class="stat"><span class="stat-num" data-target="10">0</span>+<p>Years Experience</p></div>
          <div class="stat"><span class="stat-num" data-target="98">0</span>%<p>Satisfaction Rate</p></div>
        </div>
      </div>
    </div>
  </section>

  <!-- ══════════ SERVICES ══════════ -->
  <section class="services section alt-section" id="services">
    <div class="container">
      <div class="section-header" data-aos>
        <span class="section-label">What We Offer</span>
        <h2>Our <em>Services</em></h2>
        <p>Comprehensive solutions designed to drive your success.</p>
      </div>
      <div class="services-grid">
        {services_cards if services_cards else
          '<div class="service-card"><div class="service-icon">🌟</div><h3>Our Services</h3><p>Premium services tailored for you.</p></div>'}
      </div>
    </div>
  </section>

{gallery_preview}

  <!-- ══════════ TESTIMONIALS ══════════ -->
  <section class="testimonials section" id="testimonials">
    <div class="container">
      <div class="section-header" data-aos>
        <span class="section-label">Client Stories</span>
        <h2>What They <em>Say</em></h2>
      </div>
      <div class="testimonials-grid">
        <div class="testimonial-card" data-aos>
          <div class="stars">★★★★★</div>
          <p>"Working with {name} has been an absolute game-changer for our business. Highly recommend!"</p>
          <div class="reviewer"><strong>Ahmed K.</strong> — CEO, TechCorp</div>
        </div>
        <div class="testimonial-card" data-aos>
          <div class="stars">★★★★★</div>
          <p>"Professional, reliable, and truly dedicated to results. The best decision we ever made."</p>
          <div class="reviewer"><strong>Sara M.</strong> — Director, GlobalBiz</div>
        </div>
        <div class="testimonial-card" data-aos>
          <div class="stars">★★★★★</div>
          <p>"Their expertise and dedication delivered beyond our expectations. Outstanding service!"</p>
          <div class="reviewer"><strong>James L.</strong> — Founder, StartupHub</div>
        </div>
      </div>
    </div>
  </section>

  <!-- ══════════ CONTACT ══════════ -->
  <section class="contact section alt-section" id="contact">
    <div class="container contact-grid">
      <div class="contact-info" data-aos>
        <span class="section-label">Reach Out</span>
        <h2>Let's <em>Talk</em></h2>
        {f'<div class="contact-item"><span>📞</span><div><strong>Phone</strong><a href="{call_link}">{phone}</a></div></div>' if phone else ''}
        {f'<div class="contact-item"><span>💬</span><div><strong>WhatsApp</strong><a href="{wa_link}" target="_blank">Chat on WhatsApp</a></div></div>' if whatsapp else ''}
        {f'<div class="contact-item"><span>✉️</span><div><strong>Email</strong><a href="mailto:{email}">{email}</a></div></div>' if email else ''}
        {f'<div class="contact-item"><span>📍</span><div><strong>Address</strong><p>{address}</p></div></div>' if address else ''}
        {maps_embed}
      </div>
      <form class="contact-form" id="contactForm" data-aos>
        <h3>Send a Message</h3>
        <div class="form-group">
          <input type="text"  name="name"    placeholder="Your Name"    required/>
        </div>
        <div class="form-group">
          <input type="email" name="email"   placeholder="Your Email"   required/>
        </div>
        <div class="form-group">
          <input type="tel"   name="phone"   placeholder="Your Phone"/>
        </div>
        <div class="form-group">
          <textarea name="message" rows="5"  placeholder="Your Message" required></textarea>
        </div>
        <button type="submit" class="btn btn-primary">Send Message →</button>
        <div class="form-success" id="formSuccess">✅ Message sent! We'll be in touch soon.</div>
      </form>
    </div>
  </section>

{footer}

  <!-- ══════════ FLOATING BUTTONS ══════════ -->
  {'<a href="' + wa_link + '" class="fab whatsapp-fab" target="_blank" title="Chat on WhatsApp"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="30" height="30"><path fill="#fff" d="M16 2C8.28 2 2 8.28 2 16c0 2.46.66 4.84 1.9 6.93L2 30l7.31-1.87A13.93 13.93 0 0016 30c7.72 0 14-6.28 14-14S23.72 2 16 2zm0 25.5a11.45 11.45 0 01-5.83-1.59l-.42-.25-4.34 1.11 1.14-4.22-.27-.44A11.5 11.5 0 1116 27.5zm6.3-8.6c-.34-.17-2.02-.99-2.33-1.1-.31-.12-.54-.17-.77.17-.23.34-.88 1.1-1.08 1.33-.2.22-.4.25-.74.08-.34-.17-1.44-.53-2.74-1.69-1.01-.9-1.7-2.01-1.9-2.35-.2-.34-.02-.52.15-.69.15-.15.34-.4.51-.6.17-.2.22-.34.34-.57.11-.23.06-.43-.03-.6-.08-.17-.77-1.85-1.05-2.54-.28-.67-.56-.58-.77-.59h-.65c-.23 0-.6.08-.91.4-.31.31-1.19 1.16-1.19 2.84s1.22 3.29 1.39 3.52c.17.22 2.4 3.66 5.81 5.14.81.35 1.44.56 1.93.72.81.26 1.55.22 2.13.13.65-.1 2.02-.83 2.3-1.62.29-.8.29-1.48.2-1.62-.08-.14-.31-.22-.65-.39z"/></svg></a>' if whatsapp else ''}
  {'<a href="' + call_link + '" class="fab call-fab" title="Call Us">📞</a>' if phone else ''}

  <!-- ══════════ AI ASSISTANT ══════════ -->
  {ai_widget_html}

  <script src="script.js"></script>
</body>
</html>"""

    # ─────────────────────────────────────────
    #  ABOUT PAGE
    # ─────────────────────────────────────────

    def _build_about_html(self, logo_filename, services, theme, description) -> str:
        d = self.data
        name    = d.get("business_name", "My Business")
        btype   = d.get("business_type", "")
        phone   = d.get("phone", "")
        whatsapp = d.get("whatsapp", "").replace("+","").replace(" ","")
        wa_link  = f"https://wa.me/{whatsapp}" if whatsapp else "#"
        call_link = f"tel:{phone}" if phone else "#"
        ai_widget_html = self._build_ai_widget()

        services_list = ""
        icons = ["🌟","🚀","💡","🔧","📊","🎯","✅","🏆"]
        for i, svc in enumerate(services[:8]):
            services_list += f'<li><span class="about-svc-icon">{icons[i % len(icons)]}</span>{svc}</li>'

        nav = self._nav_html(logo_filename, active="about")
        footer = self._footer_html()
        p = theme["primary"]
        s = theme["secondary"]

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <meta name="description" content="About {name} — {description}"/>
  <title>About Us — {name}</title>
  <link rel="stylesheet" href="style.css"/>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet"/>
</head>
<body>

{nav}

  <!-- ══════════ PAGE HERO ══════════ -->
  <section class="page-hero" style="background:linear-gradient(135deg,{s} 0%,{p} 100%)">
    <div class="container page-hero-content">
      <p class="hero-tag">Our Story</p>
      <h1 class="page-hero-title">About <em style="font-style:italic;color:rgba(255,255,255,0.75)">{name}</em></h1>
      <p class="page-hero-sub">Learn who we are, what drives us, and why clients trust us.</p>
      <div class="breadcrumb">
        <a href="index.html">Home</a> <span>›</span> <span>About Us</span>
      </div>
    </div>
  </section>

  <!-- ══════════ MISSION / VISION ══════════ -->
  <section class="section">
    <div class="container about-full-grid">
      <div class="about-story" data-aos>
        <span class="section-label">Our Story</span>
        <h2>Who We <em>Are</em></h2>
        <p class="about-lead">{description}</p>
        <p>Founded with a passion for delivering outstanding {btype.lower()} services, {name} has grown
           to become a trusted name in the industry. We combine deep domain expertise with a genuine
           commitment to client satisfaction — every project, every time.</p>
        <p>Our team of seasoned professionals brings together decades of combined experience,
           innovative thinking, and an unwavering focus on measurable results. From our very first
           engagement to our most complex projects, excellence is never optional.</p>
      </div>
      <div class="about-mission-cards" data-aos>
        <div class="mission-card">
          <div class="mission-icon">🎯</div>
          <h3>Our Mission</h3>
          <p>To deliver transformative {btype.lower()} solutions that exceed expectations and
             create lasting value for every client we serve.</p>
        </div>
        <div class="mission-card">
          <div class="mission-icon">🔭</div>
          <h3>Our Vision</h3>
          <p>To be the most trusted and innovative {btype.lower()} partner — known for integrity,
             quality, and results that matter.</p>
        </div>
        <div class="mission-card">
          <div class="mission-icon">💎</div>
          <h3>Our Values</h3>
          <p>Integrity · Excellence · Innovation · Client-First · Accountability —
             these aren't just words, they guide every decision we make.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- ══════════ STATS ══════════ -->
  <section class="about-stats-band alt-section section">
    <div class="container">
      <div class="stats-row">
        <div class="stat-big" data-aos>
          <span class="stat-num-big" data-target="500">0</span><sup>+</sup>
          <p>Happy Clients</p>
        </div>
        <div class="stat-big" data-aos>
          <span class="stat-num-big" data-target="10">0</span><sup>+</sup>
          <p>Years in Business</p>
        </div>
        <div class="stat-big" data-aos>
          <span class="stat-num-big" data-target="250">0</span><sup>+</sup>
          <p>Projects Delivered</p>
        </div>
        <div class="stat-big" data-aos>
          <span class="stat-num-big" data-target="98">0</span><sup>%</sup>
          <p>Client Satisfaction</p>
        </div>
      </div>
    </div>
  </section>

  <!-- ══════════ SERVICES ══════════ -->
  <section class="section">
    <div class="container">
      <div class="section-header" data-aos>
        <span class="section-label">What We Do</span>
        <h2>Our <em>Expertise</em></h2>
        <p>A comprehensive range of {btype.lower()} services built for results.</p>
      </div>
      <ul class="about-services-list" data-aos>
        {services_list if services_list else '<li><span class="about-svc-icon">🌟</span>Premium Services Tailored For You</li>'}
      </ul>
    </div>
  </section>

  <!-- ══════════ TEAM ══════════ -->
  <section class="section alt-section">
    <div class="container">
      <div class="section-header" data-aos>
        <span class="section-label">The People</span>
        <h2>Meet Our <em>Team</em></h2>
        <p>Passionate experts united by a single goal — your success.</p>
      </div>
      <div class="team-grid">
        <div class="team-card" data-aos>
          <div class="team-avatar">👨‍💼</div>
          <h3>Chief Executive</h3>
          <p class="team-role">{btype} Leader</p>
          <p class="team-bio">Visionary leader with 15+ years driving growth and innovation in the industry.</p>
        </div>
        <div class="team-card" data-aos>
          <div class="team-avatar">👩‍💻</div>
          <h3>Operations Director</h3>
          <p class="team-role">Strategy & Delivery</p>
          <p class="team-bio">Expert in operational excellence, ensuring every project is delivered on time and on budget.</p>
        </div>
        <div class="team-card" data-aos>
          <div class="team-avatar">👨‍🔬</div>
          <h3>Head of Quality</h3>
          <p class="team-role">Quality Assurance</p>
          <p class="team-bio">Dedicated to maintaining the highest standards across all our services and deliverables.</p>
        </div>
        <div class="team-card" data-aos>
          <div class="team-avatar">👩‍🎨</div>
          <h3>Client Relations</h3>
          <p class="team-role">Customer Experience</p>
          <p class="team-bio">Committed to building lasting relationships and ensuring every client feels valued.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- ══════════ CTA ══════════ -->
  <section class="about-cta section" style="background:linear-gradient(135deg,{s} 0%,{p} 100%);color:#fff;text-align:center">
    <div class="container">
      <h2 style="font-family:var(--font-display);font-size:clamp(1.8rem,4vw,2.8rem);margin-bottom:1rem">
        Ready to Work <em style="font-style:italic;opacity:.8">Together?</em>
      </h2>
      <p style="opacity:.88;max-width:540px;margin:0 auto 2rem">
        Let's talk about how {name} can help you achieve your goals.
      </p>
      <a href="index.html#contact" class="btn" style="background:#fff;color:{p};font-weight:700">Get In Touch →</a>
    </div>
  </section>

{footer}

  {'<a href="' + wa_link + '" class="fab whatsapp-fab" target="_blank" title="Chat on WhatsApp"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="30" height="30"><path fill="#fff" d="M16 2C8.28 2 2 8.28 2 16c0 2.46.66 4.84 1.9 6.93L2 30l7.31-1.87A13.93 13.93 0 0016 30c7.72 0 14-6.28 14-14S23.72 2 16 2zm0 25.5a11.45 11.45 0 01-5.83-1.59l-.42-.25-4.34 1.11 1.14-4.22-.27-.44A11.5 11.5 0 1116 27.5zm6.3-8.6c-.34-.17-2.02-.99-2.33-1.1-.31-.12-.54-.17-.77.17-.23.34-.88 1.1-1.08 1.33-.2.22-.4.25-.74.08-.34-.17-1.44-.53-2.74-1.69-1.01-.9-1.7-2.01-1.9-2.35-.2-.34-.02-.52.15-.69.15-.15.34-.4.51-.6.17-.2.22-.34.34-.57.11-.23.06-.43-.03-.6-.08-.17-.77-1.85-1.05-2.54-.28-.67-.56-.58-.77-.59h-.65c-.23 0-.6.08-.91.4-.31.31-1.19 1.16-1.19 2.84s1.22 3.29 1.39 3.52c.17.22 2.4 3.66 5.81 5.14.81.35 1.44.56 1.93.72.81.26 1.55.22 2.13.13.65-.1 2.02-.83 2.3-1.62.29-.8.29-1.48.2-1.62-.08-.14-.31-.22-.65-.39z"/></svg></a>' if whatsapp else ''}
  {'<a href="' + call_link + '" class="fab call-fab" title="Call Us">📞</a>' if phone else ''}

  <!-- ══════════ AI ASSISTANT ══════════ -->
  {ai_widget_html}

  <script src="script.js"></script>
</body>
</html>"""

    # ─────────────────────────────────────────
    #  GALLERY PAGE
    # ─────────────────────────────────────────

    def _build_gallery_html(self, logo_filename, theme, gallery_filenames) -> str:
        d = self.data
        name     = d.get("business_name", "My Business")
        btype    = d.get("business_type", "")
        phone    = d.get("phone", "")
        whatsapp = d.get("whatsapp", "").replace("+","").replace(" ","")
        wa_link  = f"https://wa.me/{whatsapp}" if whatsapp else "#"
        call_link = f"tel:{phone}" if phone else "#"
        ai_widget_html = self._build_ai_widget()

        p = theme["primary"]
        s = theme["secondary"]

        gallery_items = ""
        if gallery_filenames:
            for i, img in enumerate(gallery_filenames):
                gallery_items += f"""
        <div class="gallery-full-item" data-aos>
          <img src="{img}" alt="{name} Gallery Image {i+1}" loading="lazy"/>
          <div class="gallery-overlay">
            <span>🔍 View</span>
          </div>
        </div>"""
        else:
            gallery_items = """
        <div class="gallery-empty">
          <div style="font-size:4rem;margin-bottom:1rem">🖼️</div>
          <h3>Gallery Coming Soon</h3>
          <p>Beautiful images of our work will be added here.</p>
        </div>"""

        nav = self._nav_html(logo_filename, active="gallery")
        footer = self._footer_html()

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <meta name="description" content="{name} Gallery — Our Work"/>
  <title>Gallery — {name}</title>
  <link rel="stylesheet" href="style.css"/>
  <link rel="preconnect" href="https://fonts.googleapis.com"/>
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet"/>
</head>
<body>

{nav}

  <!-- ══════════ PAGE HERO ══════════ -->
  <section class="page-hero" style="background:linear-gradient(135deg,{s} 0%,{p} 100%)">
    <div class="container page-hero-content">
      <p class="hero-tag">Our Work</p>
      <h1 class="page-hero-title">Photo <em style="font-style:italic;color:rgba(255,255,255,0.75)">Gallery</em></h1>
      <p class="page-hero-sub">A visual showcase of our projects, team, and achievements.</p>
      <div class="breadcrumb">
        <a href="index.html">Home</a> <span>›</span> <span>Gallery</span>
      </div>
    </div>
  </section>

  <!-- ══════════ GALLERY GRID ══════════ -->
  <section class="section">
    <div class="container">
      <div class="section-header" data-aos>
        <span class="section-label">Portfolio</span>
        <h2>{len(gallery_filenames)} Image{'s' if len(gallery_filenames) != 1 else ''} of Our <em>Work</em></h2>
        <p>Explore our portfolio and see the quality we deliver.</p>
      </div>
      <div class="gallery-full-grid">
        {gallery_items}
      </div>
    </div>
  </section>

  <!-- Lightbox overlay -->
  <div class="lightbox" id="lightbox">
    <button class="lightbox-close" onclick="closeLightbox()">✕</button>
    <button class="lightbox-prev" onclick="prevImage()">‹</button>
    <button class="lightbox-next" onclick="nextImage()">›</button>
    <img id="lightbox-img" src="" alt="Gallery"/>
  </div>

{footer}

  {'<a href="' + wa_link + '" class="fab whatsapp-fab" target="_blank" title="Chat on WhatsApp"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="30" height="30"><path fill="#fff" d="M16 2C8.28 2 2 8.28 2 16c0 2.46.66 4.84 1.9 6.93L2 30l7.31-1.87A13.93 13.93 0 0016 30c7.72 0 14-6.28 14-14S23.72 2 16 2zm0 25.5a11.45 11.45 0 01-5.83-1.59l-.42-.25-4.34 1.11 1.14-4.22-.27-.44A11.5 11.5 0 1116 27.5zm6.3-8.6c-.34-.17-2.02-.99-2.33-1.1-.31-.12-.54-.17-.77.17-.23.34-.88 1.1-1.08 1.33-.2.22-.4.25-.74.08-.34-.17-1.44-.53-2.74-1.69-1.01-.9-1.7-2.01-1.9-2.35-.2-.34-.02-.52.15-.69.15-.15.34-.4.51-.6.17-.2.22-.34.34-.57.11-.23.06-.43-.03-.6-.08-.17-.77-1.85-1.05-2.54-.28-.67-.56-.58-.77-.59h-.65c-.23 0-.6.08-.91.4-.31.31-1.19 1.16-1.19 2.84s1.22 3.29 1.39 3.52c.17.22 2.4 3.66 5.81 5.14.81.35 1.44.56 1.93.72.81.26 1.55.22 2.13.13.65-.1 2.02-.83 2.3-1.62.29-.8.29-1.48.2-1.62-.08-.14-.31-.22-.65-.39z"/></svg></a>' if whatsapp else ''}
  {'<a href="' + call_link + '" class="fab call-fab" title="Call Us">📞</a>' if phone else ''}

  <script src="script.js"></script>

  <!-- ══════════ AI ASSISTANT ══════════ -->
  {ai_widget_html}

  <script>
    // Gallery lightbox
    const galleryImgs = Array.from(document.querySelectorAll('.gallery-full-item img'));
    let currentIdx = 0;
    galleryImgs.forEach((img, i) => {{
      img.parentElement.addEventListener('click', () => openLightbox(i));
    }});
    function openLightbox(idx) {{
      currentIdx = idx;
      document.getElementById('lightbox-img').src = galleryImgs[idx].src;
      document.getElementById('lightbox').classList.add('active');
      document.body.style.overflow = 'hidden';
    }}
    function closeLightbox() {{
      document.getElementById('lightbox').classList.remove('active');
      document.body.style.overflow = '';
    }}
    function prevImage() {{
      currentIdx = (currentIdx - 1 + galleryImgs.length) % galleryImgs.length;
      document.getElementById('lightbox-img').src = galleryImgs[currentIdx].src;
    }}
    function nextImage() {{
      currentIdx = (currentIdx + 1) % galleryImgs.length;
      document.getElementById('lightbox-img').src = galleryImgs[currentIdx].src;
    }}
    document.getElementById('lightbox').addEventListener('click', (e) => {{
      if (e.target.id === 'lightbox') closeLightbox();
    }});
    document.addEventListener('keydown', (e) => {{
      if (e.key === 'Escape') closeLightbox();
      if (e.key === 'ArrowLeft') prevImage();
      if (e.key === 'ArrowRight') nextImage();
    }});
  </script>
</body>
</html>"""

    # ─────────────────────────────────────────
    #  CSS Builder
    # ─────────────────────────────────────────


    def _build_ai_widget(self) -> str:
        """Return floating AI assistant HTML for injection into every page."""
        d = self.data
        name   = d.get("business_name", "us")
        btype  = d.get("business_type", "")
        phone  = d.get("phone", "")
        email  = d.get("email", "")
        wa     = d.get("whatsapp", "").replace("+", "").replace(" ", "")
        addr   = d.get("address", "")
        svcs   = [s.strip() for s in d.get("services", "").splitlines() if s.strip()]
        wa_link = f"https://wa.me/{wa}" if wa else "#"
        suggestions = []
        if svcs: suggestions.append("What services do you offer?")
        if phone or wa: suggestions.append("How can I contact you?")
        if addr: suggestions.append("Where are you located?")
        suggestions.append("What are your working hours?")
        suggestions = suggestions[:3]
        sugg_html = ''.join(
            '<button class="ai-suggestion" onclick="aiSendSuggestion(this)">' + s + '</button>'
            for s in suggestions)
        btype_str = (", a " + btype) if btype else ""
        greeting  = f'Hi! I am the assistant for <strong>{name}</strong>{btype_str}. What would you like to know?'
        svcs_js   = repr(svcs)
        name_js   = repr(name)
        btype_js  = repr(btype)
        phone_js  = repr(phone)
        email_js  = repr(email)
        wa_js     = repr(wa)
        walink_js = repr(wa_link)
        addr_js   = repr(addr)
        html = f'''
  <div id="ai-fab" class="ai-fab" onclick="toggleAiChat()" title="AI Assistant">
    <svg viewBox="0 0 40 40" width="26" height="26" fill="none" xmlns="http://www.w3.org/2000/svg">
      <path d="M8 13a3 3 0 013-3h18a3 3 0 013 3v11a3 3 0 01-3 3H13l-5 5v-5a3 3 0 01-3-3V13z" fill="white"/>
      <circle cx="15" cy="19.5" r="1.8" fill="#6366f1"/>
      <circle cx="20" cy="19.5" r="1.8" fill="#6366f1"/>
      <circle cx="25" cy="19.5" r="1.8" fill="#6366f1"/>
    </svg>
    <span class="ai-fab-label">Ask AI</span>
    <span class="ai-notif-dot"></span>
  </div>
  <div id="ai-chat-box" class="ai-chat-box" style="display:none;">
    <div class="ai-chat-header">
      <div class="ai-header-info">
        <div class="ai-avatar-sm">&#x1F916;</div>
        <div>
          <div class="ai-header-name">AI Assistant</div>
          <div class="ai-header-sub">Ask about {name}</div>
        </div>
      </div>
      <button class="ai-close-btn" onclick="toggleAiChat()">&#x2715;</button>
    </div>
    <div class="ai-chat-messages" id="aiMessages">
      <div class="ai-msg ai-msg-bot">
        <div class="ai-msg-bubble">{greeting}</div>
      </div>
    </div>
    <div class="ai-suggestions" id="aiSuggestions">{sugg_html}</div>
    <div class="ai-chat-input-row">
      <input type="text" id="aiInput" class="ai-chat-input" placeholder="Type your question&#x2026;" onkeydown="if(event.key==='Enter')aiSend()"/>
      <button class="ai-send-btn" onclick="aiSend()">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none"><path d="M22 2L11 13" stroke="white" stroke-width="2" stroke-linecap="round"/><path d="M22 2L15 22L11 13L2 9L22 2Z" stroke="white" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
    </div>
  </div>
  <script>
  const _aiData={{name:{name_js},type:{btype_js},phone:{phone_js},email:{email_js},whatsapp:{wa_js},wa_link:{walink_js},address:{addr_js},services:{svcs_js}}};
  const _aiKB=[
    {{q:["service","offer","provide","what do"],a:()=>_aiData.services.length?"We offer: <strong>"+_aiData.services.join(", ")+"</strong>. Anything specific?":"Please contact us for details."}},
    {{q:["contact","reach","call","phone","number"],a:()=>{{let p=[];if(_aiData.phone)p.push("&#x1F4DE; <a href='tel:"+_aiData.phone+"'>"+_aiData.phone+"</a>");if(_aiData.email)p.push("&#x2709; <a href='mailto:"+_aiData.email+"'>"+_aiData.email+"</a>");if(_aiData.whatsapp)p.push("&#x1F4AC; <a href='"+_aiData.wa_link+"' target='_blank'>WhatsApp</a>");return p.length?"Reach us:<br>"+p.join("<br>"):"Use our contact form.";}}}},
    {{q:["whatsapp","chat","wa"],a:()=>_aiData.whatsapp?"<a href='"+_aiData.wa_link+"' target='_blank' style='color:#25d366;font-weight:bold'>&#x1F4AC; Open WhatsApp</a>":"Please use our contact form."}},
    {{q:["address","location","where","located"],a:()=>_aiData.address?"&#x1F4CD; <strong>"+_aiData.address+"</strong>":"Contact us for location details."}},
    {{q:["hour","open","time","schedule","working"],a:()=>"Generally Mon&#x2013;Sat 9AM&#x2013;6PM. Call or WhatsApp for urgent matters!"}},
    {{q:["price","cost","fee","rate","how much"],a:()=>"Pricing varies. Contact us for a personalised quote!"}},
    {{q:["email","mail"],a:()=>_aiData.email?"&#x2709; <a href='mailto:"+_aiData.email+"'>"+_aiData.email+"</a>":"Use our contact form."}},
    {{q:["about","who","company"],a:()=>"We are <strong>"+_aiData.name+"</strong>"+(_aiData.type?", a "+_aiData.type:"")+". Visit our About page!"}},
    {{q:["gallery","photo","portfolio"],a:()=>"See our work on the <a href='gallery.html'>Gallery page</a>!"}},
    {{q:["hello","hi","hey"],a:()=>"Hello! &#x1F44B; How can I help with "+_aiData.name+" today?"}},
    {{q:["thank"],a:()=>"You're welcome! &#x1F60A;"}},
    {{q:["bye","goodbye"],a:()=>"Goodbye! Have a great day &#x1F44B;"}},
  ];
  let _aiOpen=false;
  function toggleAiChat(){{_aiOpen=!_aiOpen;const b=document.getElementById('ai-chat-box');const dot=document.querySelector('.ai-notif-dot');b.style.display=_aiOpen?'flex':'none';if(dot)dot.style.display='none';if(_aiOpen)setTimeout(()=>document.getElementById('aiInput').focus(),100);}}
  function aiSend(){{const i=document.getElementById('aiInput');const t=i.value.trim();if(!t)return;_aiAdd(t,'user');i.value='';document.getElementById('aiSuggestions').style.display='none';setTimeout(()=>_aiRespond(t),350);}}
  function aiSendSuggestion(btn){{_aiAdd(btn.textContent,'user');document.getElementById('aiSuggestions').style.display='none';setTimeout(()=>_aiRespond(btn.textContent),350);}}
  function _aiAdd(text,role){{const w=document.getElementById('aiMessages');const d=document.createElement('div');d.className='ai-msg ai-msg-'+role;const b=document.createElement('div');b.className='ai-msg-bubble';b.innerHTML=text;d.appendChild(b);w.appendChild(d);w.scrollTop=w.scrollHeight;}}
  function _aiRespond(query){{const q=query.toLowerCase();for(const e of _aiKB){{if(e.q.some(k=>q.includes(k))){{_aiAdd(e.a(),'bot');return;}}}}  _aiAdd('Great question! '+((_aiData.phone)?'Call <a href="tel:'+_aiData.phone+'">'+_aiData.phone+'</a> or ':'')+' use our contact form. &#x1F60A;','bot');}}
  </script>'''
        return html

    def _build_css(self, theme: dict) -> str:
        p  = theme["primary"]
        s  = theme["secondary"]
        ac = theme["accent"]
        return f"""/* ════════════════════════════════════════
   style.css  — Generated by AI Website Builder
   Created by ServingSol
   ════════════════════════════════════════ */

/* ── Variables ── */
:root {{
  --primary:   {p};
  --secondary: {s};
  --accent:    {ac};
  --dark:      #0f172a;
  --gray:      #64748b;
  --light:     #f8fafc;
  --white:     #ffffff;
  --radius:    12px;
  --shadow:    0 4px 24px rgba(0,0,0,.10);
  --transition: .35s cubic-bezier(.4,0,.2,1);
  --font-display: 'Playfair Display', Georgia, serif;
  --font-body:    'DM Sans', system-ui, sans-serif;
}}

/* ── Reset ── */
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ scroll-behavior: smooth; font-size: 16px; }}
body {{ font-family: var(--font-body); color: var(--dark); background: var(--white); line-height: 1.7; }}
img  {{ max-width: 100%; display: block; }}
a    {{ color: inherit; text-decoration: none; }}
ul   {{ list-style: none; }}

/* ── Container ── */
.container {{ max-width: 1160px; margin: 0 auto; padding: 0 1.5rem; }}

/* ── Section shared ── */
.section {{ padding: 6rem 0; }}
.alt-section {{ background: var(--light); }}
.section-header {{ text-align: center; margin-bottom: 3.5rem; }}
.section-label {{
  display: inline-block; font-size: .8rem; font-weight: 600; letter-spacing: .12em;
  text-transform: uppercase; color: var(--primary); margin-bottom: .75rem;
  padding: .25rem .85rem; background: color-mix(in srgb, var(--primary) 12%, transparent);
  border-radius: 99px;
}}
.section-header h2 {{ font-family: var(--font-display); font-size: clamp(2rem, 4vw, 2.8rem); }}
.section-header h2 em {{ font-style: italic; color: var(--primary); }}
.section-header p {{ color: var(--gray); max-width: 560px; margin: 1rem auto 0; }}

/* ── Buttons ── */
.btn {{
  display: inline-block; padding: .85rem 2rem; border-radius: var(--radius);
  font-weight: 600; font-size: .95rem; cursor: pointer;
  transition: all var(--transition); border: 2px solid transparent;
}}
.btn-primary {{
  background: var(--primary); color: var(--white);
  box-shadow: 0 4px 16px color-mix(in srgb, var(--primary) 40%, transparent);
}}
.btn-primary:hover {{ background: var(--secondary); transform: translateY(-2px); }}
.btn-outline {{ border-color: rgba(255,255,255,.7); color: var(--white); }}
.btn-outline:hover {{ background: rgba(255,255,255,.15); }}

/* ── AOS (simple fade-up) ── */
[data-aos] {{ opacity: 0; transform: translateY(28px); transition: opacity .7s ease, transform .7s ease; }}
[data-aos].visible {{ opacity: 1; transform: none; }}

/* ═══════════════════════════════
   NAVBAR
═══════════════════════════════ */
.navbar {{
  position: fixed; top: 0; width: 100%; z-index: 1000;
  padding: 1.1rem 0; transition: background var(--transition), box-shadow var(--transition);
}}
.navbar.scrolled {{ background: var(--white); box-shadow: var(--shadow); }}
.nav-inner {{ display: flex; align-items: center; justify-content: space-between; gap: 1.5rem; }}
.brand {{ font-family: var(--font-display); font-size: 1.4rem; font-weight: 700; color: var(--white); }}
.navbar.scrolled .brand {{ color: var(--primary); }}
.logo-img {{ height: 44px; object-fit: contain; }}
.logo-text {{ font-family: var(--font-display); font-weight: 900; font-size: 1.4rem; }}
.nav-links {{ display: flex; gap: 2rem; align-items: center; }}
.nav-links a {{ font-weight: 500; color: rgba(255,255,255,.9); transition: color var(--transition); font-size: .95rem; }}
.navbar.scrolled .nav-links a {{ color: var(--dark); }}
.nav-links a:hover, .nav-links a.active-link {{ color: var(--accent); }}
.navbar.scrolled .nav-links a.active-link {{ color: var(--primary); font-weight: 700; }}
.nav-cta {{
  background: var(--primary); color: var(--white) !important; padding: .5rem 1.3rem;
  border-radius: 99px;
}}
.hamburger {{ display: none; flex-direction: column; gap: 5px; cursor: pointer; background: none; border: none; padding: .25rem; }}
.hamburger span {{ width: 24px; height: 2px; background: var(--white); display: block; transition: all var(--transition); border-radius: 2px; }}
.navbar.scrolled .hamburger span {{ background: var(--dark); }}

/* ═══════════════════════════════
   HERO
═══════════════════════════════ */
.hero {{
  position: relative; min-height: 100vh; display: flex; align-items: center;
  overflow: hidden; color: var(--white);
}}
.hero-bg {{
  position: absolute; inset: 0; z-index: -1;
  background: linear-gradient(135deg, {s} 0%, {p} 55%, color-mix(in srgb, {p} 70%, #000) 100%);
}}
.hero-bg::after {{
  content: '';
  position: absolute; inset: 0;
  background: url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.04'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E");
}}
.hero-content {{ position: relative; padding-top: 5rem; max-width: 700px; }}
.hero-tag {{
  display: inline-block; font-size: .8rem; font-weight: 600; letter-spacing: .15em;
  text-transform: uppercase; background: rgba(255,255,255,.15);
  padding: .3rem 1rem; border-radius: 99px; margin-bottom: 1.25rem; backdrop-filter: blur(4px);
}}
.hero-title {{
  font-family: var(--font-display);
  font-size: clamp(2.5rem, 7vw, 5rem);
  line-height: 1.08; font-weight: 900; margin-bottom: 1.5rem;
  animation: heroFadeIn .9s ease both;
}}
.hero-sub {{
  font-size: 1.15rem; opacity: .88; max-width: 540px; margin-bottom: 2rem;
  animation: heroFadeIn .9s .2s ease both;
}}
.hero-btns {{ display: flex; gap: 1rem; flex-wrap: wrap; animation: heroFadeIn .9s .35s ease both; }}
.hero-phone {{
  display: inline-block; margin-top: 1.5rem; font-weight: 600;
  opacity: .85; font-size: 1.05rem; animation: heroFadeIn .9s .5s ease both;
}}
.hero-scroll-hint {{
  position: absolute; bottom: 2rem; left: 50%; transform: translateX(-50%);
  font-size: 1.4rem; animation: bounce 2s infinite; color: rgba(255,255,255,.6);
}}

@keyframes heroFadeIn {{ from {{ opacity:0; transform: translateY(30px); }} to {{ opacity:1; transform:none; }} }}
@keyframes bounce {{ 0%,100% {{ transform: translateX(-50%) translateY(0); }} 50% {{ transform: translateX(-50%) translateY(-10px); }} }}

/* ═══════════════════════════════
   PAGE HERO (About / Gallery)
═══════════════════════════════ */
.page-hero {{
  padding: 8rem 0 4rem; color: #fff; text-align: center;
}}
.page-hero-content {{ max-width: 700px; margin: 0 auto; }}
.page-hero-title {{
  font-family: var(--font-display); font-size: clamp(2.2rem,5vw,3.5rem);
  font-weight: 900; margin: 1rem 0 .75rem;
}}
.page-hero-sub {{ opacity: .85; font-size: 1.1rem; margin-bottom: 1.5rem; }}
.breadcrumb {{ font-size: .88rem; opacity: .7; }}
.breadcrumb a {{ color: #fff; }}
.breadcrumb a:hover {{ opacity: 1; text-decoration: underline; }}
.breadcrumb span {{ margin: 0 .4rem; }}

/* ═══════════════════════════════
   ABOUT
═══════════════════════════════ */
.about-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4rem; align-items: center; }}
.about-text h2 {{ font-family: var(--font-display); font-size: clamp(1.8rem,3.5vw,2.5rem); margin-bottom: 1.25rem; }}
.about-text h2 em {{ font-style: italic; color: var(--primary); }}
.about-text p {{ color: var(--gray); margin-bottom: 1rem; }}
.about-text .btn {{ margin-top: .75rem; }}
.about-card {{
  background: var(--primary); color: var(--white); border-radius: 20px;
  padding: 2.5rem; display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem;
  box-shadow: 0 20px 60px color-mix(in srgb, var(--primary) 35%, transparent);
}}
.stat {{ text-align: center; }}
.stat-num {{ font-family: var(--font-display); font-size: 2.8rem; font-weight: 900; }}
.stat p {{ font-size: .85rem; opacity: .8; margin-top: .3rem; }}

/* ── About full page ── */
.about-full-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4rem; align-items: start; }}
.about-story h2 {{ font-family: var(--font-display); font-size: clamp(1.8rem,3.5vw,2.5rem); margin-bottom:1.25rem; }}
.about-story h2 em {{ font-style:italic; color:var(--primary); }}
.about-lead {{ font-size: 1.1rem; font-weight: 500; color: var(--dark); margin-bottom: 1rem; }}
.about-story p {{ color: var(--gray); margin-bottom: 1rem; }}
.about-mission-cards {{ display: flex; flex-direction: column; gap: 1.25rem; }}
.mission-card {{
  background: var(--white); border-radius: var(--radius); padding: 1.75rem;
  box-shadow: var(--shadow); border-left: 4px solid var(--primary);
  transition: transform var(--transition);
}}
.mission-card:hover {{ transform: translateX(6px); }}
.mission-icon {{ font-size: 2rem; margin-bottom: .75rem; }}
.mission-card h3 {{ font-family: var(--font-display); font-size: 1.2rem; margin-bottom: .5rem; }}
.mission-card p {{ color: var(--gray); font-size: .93rem; }}

/* Stats band */
.stats-row {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 2rem; text-align: center; }}
.stat-big {{ padding: 1.5rem; }}
.stat-num-big {{ font-family: var(--font-display); font-size: 3rem; font-weight: 900; color: var(--primary); }}
.stat-big sup {{ font-size: 1.4rem; vertical-align: super; color: var(--primary); }}
.stat-big p {{ color: var(--gray); font-size: .9rem; margin-top: .3rem; }}

/* Services list */
.about-services-list {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px,1fr)); gap: 1rem; }}
.about-services-list li {{
  display: flex; align-items: center; gap: 1rem;
  background: var(--white); border-radius: var(--radius);
  padding: 1rem 1.25rem; box-shadow: var(--shadow);
  font-weight: 500; transition: transform var(--transition);
}}
.about-services-list li:hover {{ transform: translateY(-3px); }}
.about-svc-icon {{ font-size: 1.4rem; }}

/* Team */
.team-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px,1fr)); gap: 1.5rem; }}
.team-card {{
  background: var(--white); border-radius: var(--radius); padding: 2rem;
  box-shadow: var(--shadow); text-align: center;
  transition: transform var(--transition);
}}
.team-card:hover {{ transform: translateY(-6px); }}
.team-avatar {{ font-size: 3rem; margin-bottom: 1rem; }}
.team-card h3 {{ font-family: var(--font-display); margin-bottom: .25rem; }}
.team-role {{ color: var(--primary); font-size: .85rem; font-weight: 600; margin-bottom: .75rem; }}
.team-bio {{ color: var(--gray); font-size: .9rem; }}

/* ═══════════════════════════════
   GALLERY
═══════════════════════════════ */
.gallery-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px,1fr)); gap: 1rem; }}
.gallery-item {{
  border-radius: var(--radius); overflow: hidden;
  aspect-ratio: 4/3; box-shadow: var(--shadow);
  transition: transform var(--transition);
}}
.gallery-item img {{ width: 100%; height: 100%; object-fit: cover; }}
.gallery-item:hover {{ transform: scale(1.03); }}

.gallery-full-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 1.25rem;
}}
.gallery-full-item {{
  position: relative; border-radius: var(--radius);
  overflow: hidden; aspect-ratio: 4/3;
  box-shadow: var(--shadow); cursor: pointer;
}}
.gallery-full-item img {{ width: 100%; height: 100%; object-fit: cover; transition: transform .5s ease; }}
.gallery-full-item:hover img {{ transform: scale(1.07); }}
.gallery-overlay {{
  position: absolute; inset: 0;
  background: rgba(0,0,0,.45);
  display: flex; align-items: center; justify-content: center;
  opacity: 0; transition: opacity var(--transition);
  color: #fff; font-size: 1.4rem;
}}
.gallery-full-item:hover .gallery-overlay {{ opacity: 1; }}
.gallery-empty {{ text-align: center; padding: 4rem; color: var(--gray); grid-column: 1/-1; }}

/* Lightbox */
.lightbox {{
  display: none; position: fixed; inset: 0; z-index: 9999;
  background: rgba(0,0,0,.92); align-items: center; justify-content: center;
}}
.lightbox.active {{ display: flex; }}
.lightbox img {{ max-width: 90vw; max-height: 85vh; border-radius: var(--radius); object-fit: contain; }}
.lightbox-close {{
  position: absolute; top: 1.5rem; right: 1.5rem;
  background: rgba(255,255,255,.15); color: #fff; border: none;
  width: 44px; height: 44px; border-radius: 50%; font-size: 1.2rem;
  cursor: pointer; transition: background var(--transition);
}}
.lightbox-close:hover {{ background: rgba(255,255,255,.3); }}
.lightbox-prev, .lightbox-next {{
  position: absolute; top: 50%; transform: translateY(-50%);
  background: rgba(255,255,255,.15); color: #fff; border: none;
  width: 50px; height: 50px; border-radius: 50%; font-size: 1.8rem;
  cursor: pointer; transition: background var(--transition);
}}
.lightbox-prev {{ left: 1.5rem; }}
.lightbox-next {{ right: 1.5rem; }}
.lightbox-prev:hover, .lightbox-next:hover {{ background: rgba(255,255,255,.3); }}

/* Gallery preview on index */
.gallery-preview {{ background: var(--light); }}

/* ═══════════════════════════════
   SERVICES
═══════════════════════════════ */
.services-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1.5rem; }}
.service-card {{
  background: var(--white); border-radius: var(--radius); padding: 2rem 1.75rem;
  box-shadow: var(--shadow); transition: all var(--transition); border: 1px solid #e2e8f0;
}}
.service-card:hover {{ transform: translateY(-6px); box-shadow: 0 16px 40px rgba(0,0,0,.12); border-color: var(--primary); }}
.service-icon {{ font-size: 2.25rem; margin-bottom: 1rem; }}
.service-card h3 {{ font-family: var(--font-display); margin-bottom: .6rem; font-size: 1.15rem; }}
.service-card p  {{ color: var(--gray); font-size: .92rem; }}

/* ═══════════════════════════════
   TESTIMONIALS
═══════════════════════════════ */
.testimonials-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px,1fr)); gap: 1.5rem; }}
.testimonial-card {{
  background: var(--white); border-radius: var(--radius); padding: 2rem;
  box-shadow: var(--shadow); border-left: 4px solid var(--primary); transition: transform var(--transition);
}}
.testimonial-card:hover {{ transform: translateY(-4px); }}
.stars {{ color: #f59e0b; font-size: 1.1rem; margin-bottom: .85rem; }}
.testimonial-card p {{ color: var(--gray); font-style: italic; margin-bottom: 1rem; }}
.reviewer {{ font-weight: 600; font-size: .9rem; }}

/* ═══════════════════════════════
   CONTACT
═══════════════════════════════ */
.contact-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4rem; align-items: start; }}
.contact-info h2 {{ font-family: var(--font-display); font-size: clamp(1.8rem,3.5vw,2.5rem); margin-bottom: 1.5rem; }}
.contact-info h2 em {{ font-style: italic; color: var(--primary); }}
.contact-item {{ display: flex; gap: 1rem; align-items: flex-start; margin-bottom: 1.25rem; }}
.contact-item span {{ font-size: 1.4rem; margin-top: .1rem; }}
.contact-item strong {{ display: block; font-weight: 600; margin-bottom: .2rem; }}
.contact-item a {{ color: var(--primary); }}
.map-iframe {{ width: 100%; height: 240px; border: none; border-radius: var(--radius); margin-top: 1.5rem; }}

.contact-form h3 {{ font-family: var(--font-display); margin-bottom: 1.5rem; font-size: 1.5rem; }}
.form-group {{ margin-bottom: 1.1rem; }}
.form-group input,
.form-group textarea {{
  width: 100%; padding: .85rem 1.1rem; border: 1.5px solid #e2e8f0;
  border-radius: var(--radius); font-family: var(--font-body); font-size: .95rem;
  background: var(--white); transition: border-color var(--transition);
  outline: none; resize: vertical;
}}
.form-group input:focus,
.form-group textarea:focus {{ border-color: var(--primary); box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary) 15%, transparent); }}
.form-success {{ display: none; color: #057a55; font-weight: 600; margin-top: 1rem; }}

/* ═══════════════════════════════
   FOOTER
═══════════════════════════════ */
.footer {{ background: var(--dark); color: rgba(255,255,255,.7); padding: 4rem 0 2rem; }}
.footer-grid {{
  display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 3rem;
  padding-bottom: 2.5rem; border-bottom: 1px solid rgba(255,255,255,.1);
}}
.footer-brand h3 {{
  font-family: var(--font-display); color: var(--white);
  font-size: 1.4rem; margin-bottom: .75rem;
}}
.footer-brand p {{ font-size: .9rem; opacity: .7; }}
.footer-links h4, .footer-contact h4 {{
  color: var(--white); font-size: .95rem; font-weight: 700;
  margin-bottom: 1rem; text-transform: uppercase; letter-spacing: .08em;
}}
.footer-links ul li {{ margin-bottom: .5rem; }}
.footer-links ul li a {{ font-size: .9rem; opacity: .7; transition: opacity var(--transition); }}
.footer-links ul li a:hover {{ opacity: 1; color: var(--accent); }}
.footer-contact p {{ font-size: .9rem; opacity: .7; margin-bottom: .4rem; }}
.footer-contact a {{ color: var(--accent); }}
.footer-bottom {{
  display: flex; justify-content: space-between; align-items: center;
  padding-top: 1.5rem; font-size: .85rem; opacity: .6; flex-wrap: wrap; gap: .5rem;
}}
.footer-bottom strong {{ color: var(--white); opacity: 1; }}
.footer-credit {{ font-style: italic; }}
.footer-credit strong {{ color: var(--accent); opacity: 1; }}

/* ═══════════════════════════════
   FLOATING BUTTONS
═══════════════════════════════ */
.fab {{
  position: fixed; z-index: 999; width: 58px; height: 58px;
  display: flex; align-items: center; justify-content: center;
  font-size: 1.4rem; border-radius: 50%; box-shadow: 0 6px 24px rgba(0,0,0,.2);
  transition: transform var(--transition); right: 1.5rem;
}}
.fab:hover {{ transform: scale(1.1); }}
.whatsapp-fab {{
  background: #25d366;
  bottom: 5.5rem;
  box-shadow: 0 4px 20px rgba(37,211,102,.4);
}}
.whatsapp-fab:hover {{ transform: scale(1.12); box-shadow: 0 6px 28px rgba(37,211,102,.55); }}
.call-fab      {{ background: var(--primary); bottom: 1.5rem; }}

/* ═══════════════════════════════
   AI ASSISTANT FLOATING WIDGET
═══════════════════════════════ */
.ai-fab {{
  position: fixed;
  right: 1.5rem;
  bottom: 10rem;
  z-index: 1000;
  display: flex;
  align-items: center;
  gap: 8px;
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: white;
  border-radius: 30px;
  padding: 0 18px 0 12px;
  height: 52px;
  cursor: pointer;
  box-shadow: 0 4px 20px rgba(99,102,241,.45);
  transition: transform .2s, box-shadow .2s;
  user-select: none;
}}
.ai-fab:hover {{ transform: scale(1.06); box-shadow: 0 6px 28px rgba(99,102,241,.6); }}
.ai-fab-label {{ font-size: .85rem; font-weight: 700; letter-spacing: .3px; white-space: nowrap; }}
.ai-notif-dot {{
  position: absolute;
  top: -4px; right: -4px;
  width: 12px; height: 12px;
  background: #f59e0b;
  border-radius: 50%;
  border: 2px solid white;
  animation: ai-pulse 1.8s infinite;
}}
@keyframes ai-pulse {{ 0%,100%{{transform:scale(1);opacity:1;}} 50%{{transform:scale(1.35);opacity:.7;}} }}

.ai-chat-box {{
  position: fixed;
  right: 1.5rem;
  bottom: 10rem;
  z-index: 1001;
  width: 340px;
  max-height: 480px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 12px 40px rgba(0,0,0,.18);
  flex-direction: column;
  overflow: hidden;
  transform-origin: bottom right;
  animation: ai-pop .25s ease;
}}
@keyframes ai-pop {{ from{{transform:scale(.85);opacity:0;}} to{{transform:scale(1);opacity:1;}} }}
.ai-chat-header {{
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: white;
  padding: 14px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
}}
.ai-header-info {{ display: flex; align-items: center; gap: 10px; }}
.ai-avatar-sm {{ font-size: 1.5rem; line-height: 1; }}
.ai-header-name {{ font-weight: 700; font-size: .95rem; }}
.ai-header-sub {{ font-size: .75rem; opacity: .85; }}
.ai-close-btn {{
  background: rgba(255,255,255,.2); border: none; color: white;
  width: 28px; height: 28px; border-radius: 50%; cursor: pointer;
  font-size: .85rem; display: flex; align-items: center; justify-content: center;
  transition: background .2s;
}}
.ai-close-btn:hover {{ background: rgba(255,255,255,.35); }}
.ai-chat-messages {{
  flex: 1;
  overflow-y: auto;
  padding: 14px 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: #f8faff;
  min-height: 0;
}}
.ai-msg {{ display: flex; }}
.ai-msg-bot {{ justify-content: flex-start; }}
.ai-msg-user {{ justify-content: flex-end; }}
.ai-msg-bubble {{
  max-width: 82%;
  padding: 10px 13px;
  border-radius: 14px;
  font-size: .84rem;
  line-height: 1.45;
}}
.ai-msg-bot .ai-msg-bubble {{
  background: white;
  color: #1e293b;
  border-bottom-left-radius: 4px;
  box-shadow: 0 1px 4px rgba(0,0,0,.08);
}}
.ai-msg-user .ai-msg-bubble {{
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: white;
  border-bottom-right-radius: 4px;
}}
.ai-msg-bubble a {{ color: #6366f1; text-decoration: underline; }}
.ai-msg-user .ai-msg-bubble a {{ color: #c7d2fe; }}
.ai-suggestions {{
  padding: 8px 10px 4px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  background: #f8faff;
  border-top: 1px solid #e2e8f0;
  flex-shrink: 0;
}}
.ai-suggestion {{
  background: white;
  border: 1px solid #c7d2fe;
  color: #6366f1;
  font-size: .75rem;
  padding: 5px 10px;
  border-radius: 20px;
  cursor: pointer;
  transition: background .2s, color .2s;
  font-weight: 500;
}}
.ai-suggestion:hover {{ background: #6366f1; color: white; border-color: #6366f1; }}
.ai-chat-input-row {{
  display: flex;
  gap: 8px;
  padding: 10px 12px;
  background: white;
  border-top: 1px solid #e2e8f0;
  flex-shrink: 0;
}}
.ai-chat-input {{
  flex: 1;
  border: 1px solid #e2e8f0;
  border-radius: 22px;
  padding: 9px 14px;
  font-size: .84rem;
  outline: none;
  transition: border-color .2s;
  color: #1e293b;
  background: #f8faff;
}}
.ai-chat-input:focus {{ border-color: #6366f1; background: white; }}
.ai-send-btn {{
  width: 38px; height: 38px;
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  border: none; border-radius: 50%; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  transition: transform .2s, box-shadow .2s;
  flex-shrink: 0;
}}
.ai-send-btn:hover {{ transform: scale(1.1); box-shadow: 0 4px 12px rgba(99,102,241,.4); }}

/* ═══════════════════════════════
   RESPONSIVE
═══════════════════════════════ */
@media (max-width: 900px) {{
  .about-grid        {{ grid-template-columns: 1fr; gap: 2.5rem; }}
  .about-full-grid   {{ grid-template-columns: 1fr; gap: 2.5rem; }}
  .contact-grid      {{ grid-template-columns: 1fr; gap: 2.5rem; }}
  .about-card        {{ grid-template-columns: repeat(3,1fr); }}
  .stats-row         {{ grid-template-columns: repeat(2,1fr); }}
  .footer-grid       {{ grid-template-columns: 1fr 1fr; }}
}}

@media (max-width: 700px) {{
  .nav-links {{ display: none; flex-direction: column; position: absolute; top: 100%; left: 0;
               width: 100%; background: var(--white); padding: 1.5rem 2rem; gap: 1.25rem;
               box-shadow: var(--shadow); border-top: 2px solid var(--primary); }}
  .nav-links.open {{ display: flex; }}
  .nav-links a {{ color: var(--dark) !important; }}
  .hamburger {{ display: flex; }}
  .brand {{ color: var(--white); }}
  .about-card {{ grid-template-columns: 1fr 1fr; }}
  .section {{ padding: 4rem 0; }}
  .footer-grid {{ grid-template-columns: 1fr; gap: 2rem; }}
  .footer-bottom {{ flex-direction: column; text-align: center; }}
}}

@media (max-width: 480px) {{
  .hero-title {{ font-size: 2.4rem; }}
  .about-card {{ grid-template-columns: 1fr; }}
  .stats-row  {{ grid-template-columns: 1fr 1fr; }}
  .gallery-full-grid {{ grid-template-columns: 1fr; }}
}}
"""

    # ─────────────────────────────────────────
    #  JS Builder
    # ─────────────────────────────────────────

    def _build_js(self) -> str:
        return """/* ════════════════════════════════════════
   script.js — Generated by AI Website Builder
   Created by ServingSol
   ════════════════════════════════════════ */

// ── Navbar scroll effect ──────────────────
const navbar = document.getElementById('navbar');
if (navbar) {
  window.addEventListener('scroll', () => {
    navbar.classList.toggle('scrolled', window.scrollY > 60);
  });
  // Trigger once on load so pages that start scrolled get correct style
  navbar.classList.toggle('scrolled', window.scrollY > 60);
}

// ── Hamburger menu ────────────────────────
const hamburger = document.getElementById('hamburger');
const navLinks  = document.getElementById('navLinks');
if (hamburger && navLinks) {
  hamburger.addEventListener('click', () => {
    navLinks.classList.toggle('open');
  });
  navLinks.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', () => navLinks.classList.remove('open'));
  });
}

// ── Scroll-reveal (simple AOS substitute) ─
const observer = new IntersectionObserver(
  (entries) => entries.forEach(e => { if (e.isIntersecting) { e.target.classList.add('visible'); } }),
  { threshold: 0.12 }
);
document.querySelectorAll('[data-aos]').forEach(el => observer.observe(el));

// ── Animated counters (.stat-num and .stat-num-big) ──
function animateCounter(el) {
  const target = +el.dataset.target;
  const dur    = 1800;
  const step   = target / (dur / 16);
  let current  = 0;
  const timer  = setInterval(() => {
    current += step;
    if (current >= target) { current = target; clearInterval(timer); }
    el.textContent = Math.floor(current);
  }, 16);
}
const counterObs = new IntersectionObserver((entries) => {
  entries.forEach(e => {
    if (e.isIntersecting) {
      animateCounter(e.target);
      counterObs.unobserve(e.target);
    }
  });
}, { threshold: 0.4 });
document.querySelectorAll('.stat-num, .stat-num-big').forEach(el => counterObs.observe(el));

// ── Contact form ──────────────────────────
const form    = document.getElementById('contactForm');
const success = document.getElementById('formSuccess');
if (form) {
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const inputs = form.querySelectorAll('[required]');
    let valid = true;
    inputs.forEach(inp => {
      if (!inp.value.trim()) { inp.style.borderColor = '#ef4444'; valid = false; }
      else                    { inp.style.borderColor = ''; }
    });
    if (!valid) return;
    const btn = form.querySelector('button[type="submit"]');
    btn.textContent = 'Sending…';
    btn.disabled = true;
    setTimeout(() => {
      btn.textContent = 'Send Message →';
      btn.disabled = false;
      if (success) { success.style.display = 'block'; }
      form.reset();
      setTimeout(() => { if (success) success.style.display = 'none'; }, 5000);
    }, 1200);
  });
}

// ── Smooth-scroll for anchor links ───────
document.querySelectorAll('a[href^="#"]').forEach(a => {
  a.addEventListener('click', (e) => {
    const target = document.querySelector(a.getAttribute('href'));
    if (target) { e.preventDefault(); target.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
  });
});
"""
