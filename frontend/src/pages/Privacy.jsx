import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Privacy() {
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
        <h1 className="text-4xl font-black text-stone-900 mb-2">Privacy Policy</h1>
        <p className="text-stone-500 text-sm mb-8">Last updated: 10-24-2026</p>

        <div className="bg-white rounded-2xl border border-stone-200 p-8 space-y-8">
          
          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">1. Introduction</h2>
            <p className="text-stone-600 leading-relaxed">
              FoodFlow AI operates the FoodFlow AI platform. This page informs you of our policies regarding the collection, use, and disclosure of personal data when you use our Service and the choices you have associated with that data.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">2. Information Collection and Use</h2>
            <p className="text-stone-600 leading-relaxed mb-4">
              We collect several different types of information for various purposes to provide and improve our Service to you.
            </p>
            <div className="space-y-4">
              <div>
                <h3 className="font-bold text-stone-800 mb-2">Types of Data Collected:</h3>
                <ul className="list-disc list-inside text-stone-600 space-y-2">
                  <li><strong>Personal Data:</strong> Email address, name, phone number, address, cookies and usage data</li>
                  <li><strong>Business Data:</strong> Restaurant information, menu items, sales data, and demand predictions</li>
                  <li><strong>Usage Data:</strong> Browser type, IP address, pages visited, time and date of visits, time spent on pages</li>
                  <li><strong>Payment Data:</strong> Payment method, billing address, and transaction history</li>
                </ul>
              </div>
            </div>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">3. Use of Data</h2>
            <p className="text-stone-600 leading-relaxed mb-4">
              FoodFlow AI uses the collected data for various purposes:
            </p>
            <ul className="list-disc list-inside text-stone-600 space-y-2">
              <li>To provide and maintain our Service</li>
              <li>To notify you about changes to our Service</li>
              <li>To allow you to participate in interactive features of our Service</li>
              <li>To provide customer support and respond to your inquiries</li>
              <li>To gather analysis or valuable information so we can improve our Service</li>
              <li>To monitor the usage of our Service</li>
              <li>To detect, prevent and address technical and security issues</li>
              <li>To provide you with news, special offers and general information</li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">4. Security of Data</h2>
            <p className="text-stone-600 leading-relaxed">
              The security of your data is important to us, but remember that no method of transmission over the Internet or method of electronic storage is 100% secure. While we strive to use commercially acceptable means to protect your Personal Data, we cannot guarantee its absolute security.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">5. Changes to This Privacy Policy</h2>
            <p className="text-stone-600 leading-relaxed">
              We may update our Privacy Policy from time to time. We will notify you of any changes by posting the new Privacy Policy on this page and updating the "Last updated" date at the top of this Privacy Policy.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">6. Contact Us</h2>
            <p className="text-stone-600 leading-relaxed">
              If you have any questions about this Privacy Policy, please contact us at:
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
