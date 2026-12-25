import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Cookies() {
  const navigate = useNavigate();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  return (
    <div className="min-h-screen bg-stone-50">
      {/* Navbar */}
      <nav className="bg-white border-b border-stone-200 px-6 py-4">
        <div className="max-w-4xl mx-auto flex items-center justify-between">
          <button onClick={() => navigate('/')} className="flex items-center gap-2 group">
            <img 
              src="/foodflow-logo.png" 
              alt="FoodFlow AI" 
              className="h-11 w-auto object-contain"
            />
          </button>
          <button onClick={() => navigate('/')} className="text-sm text-stone-600 hover:text-stone-900 font-semibold px-3 py-1.5 transition-colors">
            ← Back
          </button>
        </div>
      </nav>

      {/* Content */}
      <div className="max-w-4xl mx-auto px-6 py-12">
        <h1 className="text-4xl font-black text-stone-900 mb-2">Cookie Policy</h1>
        <p className="text-stone-500 text-sm mb-8">Last updated: 10-24-2026</p>

        <div className="bg-white rounded-2xl border border-stone-200 p-8 space-y-8">
          
          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">1. What Are Cookies</h2>
            <p className="text-stone-600 leading-relaxed">
              Cookies are small pieces of data stored on your device that help us remember information about you. They are widely used to make websites work, as well as to provide information to the owners of the site. At FoodFlow AI, we use cookies to enhance your experience on our platform.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">2. How We Use Cookies</h2>
            <p className="text-stone-600 leading-relaxed mb-4">
              We use cookies for the following purposes:
            </p>
            <div className="space-y-4">
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Essential Cookies:</h3>
                <p className="text-stone-600">These cookies are necessary for the website to function properly. They enable basic functions like page navigation and access to secure areas of the website.</p>
              </div>
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Performance Cookies:</h3>
                <p className="text-stone-600">These cookies help us understand how visitors interact with our website by collecting and reporting information anonymously.</p>
              </div>
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Functional Cookies:</h3>
                <p className="text-stone-600">These cookies enable the website to provide enhanced functionality and personalization. They may be set by us or by third parties whose services we use.</p>
              </div>
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Targeting Cookies:</h3>
                <p className="text-stone-600">These cookies may be set through our site by our advertising partners to build a profile of your interests and show you relevant adverts on other sites.</p>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">3. Types of Cookies We Use</h2>
            <div className="space-y-4">
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Session Cookies:</h3>
                <p className="text-stone-600">These are temporary cookies that expire when you close your browser. They help us maintain your session and provide a smooth user experience.</p>
              </div>
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Persistent Cookies:</h3>
                <p className="text-stone-600">These cookies remain on your device for a set period, even after you close your browser. We use them to remember your preferences and login information.</p>
              </div>
              <div>
                <h3 className="font-bold text-stone-800 mb-2">First-Party Cookies:</h3>
                <p className="text-stone-600">These are cookies set by us directly on your device.</p>
              </div>
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Third-Party Cookies:</h3>
                <p className="text-stone-600">These are cookies set by third-party services, such as analytics providers or advertising networks.</p>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">4. Your Cookie Choices</h2>
            <p className="text-stone-600 leading-relaxed mb-4">
              Most web browsers allow you to control cookies through your browser settings. You can:
            </p>
            <ul className="list-disc list-inside text-stone-600 space-y-2">
              <li>View what cookies you have on your device and delete them</li>
              <li>Block third-party cookies</li>
              <li>Block cookies from particular sites</li>
              <li>Block all cookies by default</li>
            </ul>
            <p className="text-stone-600 leading-relaxed mt-4">
              Please note that disabling essential cookies may affect the functionality and performance of our website.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">5. Data Retention</h2>
            <p className="text-stone-600 leading-relaxed">
              We retain cookie data for different periods depending on the type of cookie. Session cookies are deleted when you close your browser, while persistent cookies may be retained for up to one year, unless you manually delete them or unless you choose to opt-out.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">6. Third-Party Services</h2>
            <p className="text-stone-600 leading-relaxed">
              We may use third-party services such as Google Analytics to help us understand how users use our platform. These services may use cookies to collect information about your use of the site on our behalf, including your IP address, browser type, and the pages you visit.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">7. Changes to This Cookie Policy</h2>
            <p className="text-stone-600 leading-relaxed">
              We may update this Cookie Policy from time to time to reflect changes in our practices or for other operational, legal, or regulatory reasons. We will notify you by posting the updated policy on our website.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">8. Contact Us</h2>
            <p className="text-stone-600 leading-relaxed">
              If you have any questions about our Cookie Policy, please contact us at:
            </p>
            <p className="text-stone-600 mt-3">
              Use the <a href="/feedback" className="font-semibold text-orange-600 underline">Feedback</a> page in the app.
            </p>
          </section>

        </div>
      </div>
    </div>
  );
}
