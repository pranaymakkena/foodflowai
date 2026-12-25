import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Linkedin, Twitter, Mail } from 'lucide-react';
import pranayImg from '../images/pranay.jpeg';
import shwethanImg from '../images/shwethan.jpeg';

export default function About() {
  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);
  return (
    <div className="min-h-screen bg-surface">
      {/* Header Navigation */}
      <nav className="sticky top-0 z-50 bg-white border-b border-stone-200 backdrop-blur-sm">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex justify-between items-center">
          <Link to="/" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <img 
              src="/foodflow-logo.png" 
              alt="FoodFlow AI Logo" 
              className="h-11 w-auto object-contain"
            />
          </Link>
          <Link to="/" className="text-stone-600 hover:text-stone-900 font-semibold transition-colors">
            ← Back to Home
          </Link>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="py-16 sm:py-24 px-4 sm:px-6">
        <div className="max-w-4xl mx-auto text-center mb-16">
          <h1 className="text-4xl sm:text-5xl font-black text-stone-900 mb-6">
            About FoodFlow AI
          </h1>
          <p className="text-lg sm:text-xl text-stone-600 font-semibold mb-4">
            Built to help food service teams cut waste, reduce costs, and serve smarter
          </p>
          <p className="text-stone-500 text-sm font-semibold">
            Founded in October 2026
          </p>
        </div>

        {/* Our Story */}
        <div className="max-w-4xl mx-auto bg-white rounded-2xl border border-stone-200 shadow-sm p-8 sm:p-12 mb-16">
          <h2 className="text-3xl font-black text-stone-900 mb-4">Our Story</h2>
          <p className="text-stone-600 font-semibold text-lg leading-relaxed mb-4">
            Every restaurant, catering operation, and food service venue faces the same challenge: 
            predicting how much to prepare. Too little and guests leave disappointed. Too much and 
            margins disappear before the doors even close.
          </p>
          <p className="text-stone-600 font-semibold text-lg leading-relaxed">
            FoodFlow AI was born from the belief that data-driven insights should be simple, actionable, 
            and within reach for every kitchen. We're building the tools that turn sales history, 
            patterns, and real-time data into one clear forecast—so your team can focus on what they 
            do best: preparing amazing food.
          </p>
        </div>
      </section>

      {/* Founders Section */}
      <section className="py-16 sm:py-24 px-4 sm:px-6 bg-stone-50">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-14">
            <p className="text-xs font-black uppercase tracking-widest text-brand-500 mb-3">The Team</p>
            <h2 className="text-3xl sm:text-4xl font-black text-stone-900 mb-2">Meet the founders</h2>
            <p className="text-stone-500 font-semibold">The people behind FoodFlow AI</p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-8">
            {/* Founder 1: Pranay */}
            <div className="bg-white rounded-3xl border border-stone-200 shadow-sm hover:shadow-lg transition-all duration-300 p-8 flex flex-col items-center text-center group">
              {/* Circular photo with ring */}
              <div className="relative mb-6">
                <div className="w-36 h-36 rounded-full overflow-hidden ring-4 ring-brand-100 group-hover:ring-brand-300 transition-all duration-300 shadow-md">
                  <img
                    src={pranayImg}
                    alt="Pranay Makkena"
                    className="w-full h-full object-cover object-top"
                  />
                </div>
                {/* Role badge */}
                <span className="absolute -bottom-2 left-1/2 -translate-x-1/2 bg-brand-500 text-white text-[10px] font-black uppercase tracking-wider px-3 py-1 rounded-full whitespace-nowrap shadow">
                  Founder & CEO
                </span>
              </div>

              <h3 className="text-xl font-black text-stone-900 mt-3 mb-3">Pranay Makkena</h3>
              <p className="text-stone-500 text-sm font-semibold leading-relaxed mb-6">
                Pranay builds operational systems for food service networks. His background in supply
                chain optimization and data analysis shapes FoodFlow AI's core mission: making kitchen
                operations more predictable, efficient, and profitable.
              </p>

              <div className="flex gap-4 mt-auto">
                <a href="https://in.linkedin.com/in/pranaymakkena" target="_blank" rel="noopener noreferrer"
                  className="w-9 h-9 rounded-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-400 flex items-center justify-center transition-all">
                  <Linkedin className="w-4 h-4" />
                </a>
                <a href="https://twitter.com/pranaymakkena" target="_blank" rel="noopener noreferrer"
                  className="w-9 h-9 rounded-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-400 flex items-center justify-center transition-all">
                  <Twitter className="w-4 h-4" />
                </a>
                <a href="mailto:pranaymakkena@gmail.com"
                  className="w-9 h-9 rounded-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-400 flex items-center justify-center transition-all">
                  <Mail className="w-4 h-4" />
                </a>
              </div>
            </div>

            {/* Founder 2: Shwethan */}
            <div className="bg-white rounded-3xl border border-stone-200 shadow-sm hover:shadow-lg transition-all duration-300 p-8 flex flex-col items-center text-center group">
              {/* Circular photo with ring */}
              <div className="relative mb-6">
                <div className="w-36 h-36 rounded-full overflow-hidden ring-4 ring-brand-100 group-hover:ring-brand-300 transition-all duration-300 shadow-md">
                  <img
                    src={shwethanImg}
                    alt="Shwethan Kumar Anumalla"
                    className="w-full h-full object-cover object-top"
                  />
                </div>
                {/* Role badge */}
                <span className="absolute -bottom-2 left-1/2 -translate-x-1/2 bg-brand-500 text-white text-[10px] font-black uppercase tracking-wider px-3 py-1 rounded-full whitespace-nowrap shadow">
                  Co-Founder & CTO
                </span>
              </div>

              <h3 className="text-xl font-black text-stone-900 mt-3 mb-3">Shwethan Kumar Anumalla</h3>
              <p className="text-stone-500 text-sm font-semibold leading-relaxed mb-6">
                Shwethan is a machine learning engineer who turns complex data into intuitive insights.
                He engineered FoodFlow AI's forecasting engine to be accurate, scalable, and actionable
                for every kitchen size.
              </p>

              <div className="flex gap-4 mt-auto">
                <a href="https://in.linkedin.com/in/shwethan-kumar-anumalla-986076252" target="_blank" rel="noopener noreferrer"
                  className="w-9 h-9 rounded-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-400 flex items-center justify-center transition-all">
                  <Linkedin className="w-4 h-4" />
                </a>
                <a href="https://twitter.com/shwethankumar977" target="_blank" rel="noopener noreferrer"
                  className="w-9 h-9 rounded-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-400 flex items-center justify-center transition-all">
                  <Twitter className="w-4 h-4" />
                </a>
                <a href="mailto:shwethankumar977@gmail.com"
                  className="w-9 h-9 rounded-full bg-stone-100 hover:bg-brand-500 hover:text-white text-stone-400 flex items-center justify-center transition-all">
                  <Mail className="w-4 h-4" />
                </a>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Values Section */}
      <section className="py-16 sm:py-24 px-4 sm:px-6">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-black text-stone-900 mb-2">Our Values</h2>
            <p className="text-stone-600 font-semibold">What drives us every day</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            <div className="bg-stone-50 rounded-xl p-8 border border-stone-200">
              <div className="text-4xl mb-4">🎯</div>
              <h3 className="text-xl font-black text-stone-900 mb-2">Practical Impact</h3>
              <p className="text-stone-600 font-semibold">
                We build for real kitchens. Every feature must solve a problem your team faces today.
              </p>
            </div>

            <div className="bg-stone-50 rounded-xl p-8 border border-stone-200">
              <div className="text-4xl mb-4">🤝</div>
              <h3 className="text-xl font-black text-stone-900 mb-2">Accessibility</h3>
              <p className="text-stone-600 font-semibold">
                Advanced forecasting shouldn't require a data science degree. Clear, simple, actionable.
              </p>
            </div>

            <div className="bg-stone-50 rounded-xl p-8 border border-stone-200">
              <div className="text-4xl mb-4">🌱</div>
              <h3 className="text-xl font-black text-stone-900 mb-2">Sustainability</h3>
              <p className="text-stone-600 font-semibold">
                Reducing food waste helps your bottom line and the planet. Both matter to us.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-16 sm:py-24 px-4 sm:px-6 bg-brand-50 border-t border-brand-100">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl sm:text-4xl font-black text-stone-900 mb-4">Ready to transform your kitchen?</h2>
          <p className="text-lg text-stone-600 font-semibold mb-8">
            Join food service teams cutting waste and boosting profits with FoodFlow AI.
          </p>
          <div className="flex flex-col sm:flex-row justify-center gap-4">
            <Link
              to="/signup"
              className="px-8 py-3 bg-brand-500 hover:bg-brand-600 text-white font-black rounded-xl text-sm transition-colors"
            >
              Get Started
            </Link>
            <Link
              to="/"
              className="px-8 py-3 border-2 border-brand-500 text-brand-500 hover:bg-brand-50 font-black rounded-xl text-sm transition-colors"
            >
              Learn More
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-stone-900 text-stone-300 py-12 px-4 sm:px-6">
        <div className="max-w-6xl mx-auto">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-8 mb-8">
            <div>
              <div className="flex items-center gap-2 mb-4">
                <img 
                  src="/foodflow-logo.png" 
                  alt="FoodFlow AI Logo" 
                  className="h-11 w-auto object-contain"
                />
                <span className="text-lg font-black text-white">FoodFlow AI</span>
              </div>
              <p className="text-sm font-semibold">Smarter forecasting for food service.</p>
            </div>
            <div>
              <h4 className="text-white font-black text-sm mb-4 uppercase tracking-wider">Product</h4>
              <ul className="space-y-2 text-sm">
                <li><a href="#" className="hover:text-white transition-colors">Features</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Pricing</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Dashboard</a></li>
              </ul>
            </div>
            <div>
              <h4 className="text-white font-black text-sm mb-4 uppercase tracking-wider">Company</h4>
              <ul className="space-y-2 text-sm">
                <li><Link to="/about" className="hover:text-white transition-colors">About</Link></li>
                <li><a href="#" className="hover:text-white transition-colors">Blog</a></li>
                <li><a href="#" className="hover:text-white transition-colors">Careers</a></li>
              </ul>
            </div>
            <div>
              <h4 className="text-white font-black text-sm mb-4 uppercase tracking-wider">Legal</h4>
              <ul className="space-y-2 text-sm">
                <li><Link to="/terms" className="hover:text-white transition-colors">Terms</Link></li>
                <li><Link to="/privacy" className="hover:text-white transition-colors">Privacy</Link></li>
                <li><Link to="/cookies" className="hover:text-white transition-colors">Cookies</Link></li>
              </ul>
            </div>
          </div>
          <div className="border-t border-stone-700 pt-8 flex flex-col sm:flex-row justify-between items-center">
            <p className="text-xs font-semibold mb-4 sm:mb-0">© 2026 FoodFlow AI. All rights reserved.</p>
            <div className="flex gap-6">
              <a href="#" className="text-stone-400 hover:text-white transition-colors">
                <Linkedin className="w-4 h-4" />
              </a>
              <a href="#" className="text-stone-400 hover:text-white transition-colors">
                <Twitter className="w-4 h-4" />
              </a>
              <a href="#" className="text-stone-400 hover:text-white transition-colors">
                <Mail className="w-4 h-4" />
              </a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
