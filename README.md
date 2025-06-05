<!DOCTYPE html><html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>WorkSetu Staffing Solutions</title>
  <style>
    body { font-family: sans-serif; margin: 0; padding: 0; }
    header, nav, footer { background: #1e3a8a; color: white; padding: 1rem; text-align: center; }
    nav button { margin: 0 0.5rem; padding: 0.5rem; cursor: pointer; }
    section { padding: 2rem; }
    .lang-switch { position: absolute; top: 1rem; right: 1rem; }
    .hidden { display: none; }
  </style>
</head>
<body>
  <div class="lang-switch">
    <button onclick="setLang('en')">English</button>
    <button onclick="setLang('hi')">हिन्दी</button>
  </div>  <header>
    <h1 class="en">WorkSetu Staffing Solutions</h1>
    <h1 class="hi hidden">वर्कसेतु स्टाफिंग सॉल्यूशंस</h1>
    <p class="en">Connecting talent with opportunity across all sectors</p>
    <p class="hi hidden">हर सेक्टर में अवसर और प्रतिभा के बीच सेतु</p>
  </header>  <nav>
    <button onclick="scrollToSection('about')">About</button>
    <button onclick="scrollToSection('services')">Services</button>
    <button onclick="scrollToSection('clients')">For Clients</button>
    <button onclick="scrollToSection('jobseekers')">Job Seekers</button>
    <button onclick="scrollToSection('contact')">Contact</button>
  </nav>  <section id="about">
    <h2 class="en">About Us</h2>
    <h2 class="hi hidden">हमारे बारे में</h2>
    <p class="en">We are a bridge between companies and skilled manpower across industries.</p>
    <p class="hi hidden">हम उद्योगों में कंपनियों और कुशल कर्मचारियों के बीच एक सेतु हैं।</p>
  </section>  <section id="services">
    <h2 class="en">Our Services</h2>
    <h2 class="hi hidden">हमारी सेवाएं</h2>
    <ul>
      <li class="en">IT, Construction, Healthcare, Retail, Security, and more</li>
      <li class="hi hidden">आईटी, निर्माण, स्वास्थ्य, खुदरा, सुरक्षा और अन्य सेवाएं</li>
    </ul>
  </section>  <section id="clients">
    <h2 class="en">Request Staff</h2>
    <h2 class="hi hidden">स्टाफ के लिए अनुरोध करें</h2>
    <form>
      <input type="text" placeholder="Company Name" required><br><br>
      <input type="email" placeholder="Email" required><br><br>
      <textarea placeholder="Staff requirements..." required></textarea><br><br>
      <button type="submit">Submit</button>
    </form>
  </section>  <section id="jobseekers">
    <h2 class="en">Apply for Job</h2>
    <h2 class="hi hidden">नौकरी के लिए आवेदन करें</h2>
    <form>
      <input type="text" placeholder="Your Name" required><br><br>
      <input type="tel" placeholder="Phone Number" required><br><br>
      <select>
        <option class="en">Select Sector</option>
        <option class="hi hidden">सेक्टर चुनें</option>
        <option>IT</option>
        <option>Construction</option>
        <option>Security</option>
        <option>Retail</option>
      </select><br><br>
      <button type="submit">Apply</button>
    </form>
  </section>  <section id="contact">
    <h2 class="en">Contact Us</h2>
    <h2 class="hi hidden">संपर्क करें</h2>
    <p>Email: info@worksetu.com</p>
    <p>Phone: +91-90000-00000</p>
    <p><a href="https://wa.me/919000000000">WhatsApp Us</a></p>
  </section>  <footer>
    <p>&copy; 2025 WorkSetu Staffing Solutions</p>
  </footer>  <script>
    function setLang(lang) {
      document.querySelectorAll('.en').forEach(e => e.classList.toggle('hidden', lang !== 'en'));
      document.querySelectorAll('.hi').forEach(e => e.classList.toggle('hidden', lang !== 'hi'));
    }
    function scrollToSection(id) {
      document.getElementById(id).scrollIntoView({ behavior: 'smooth' });
    }
  </script></body>
</html>
