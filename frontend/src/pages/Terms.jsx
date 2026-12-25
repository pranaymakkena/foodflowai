import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';

export default function Terms() {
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
              src="/foodsavo.png" 
              alt="FoodSavo" 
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
        <h1 className="text-4xl font-black text-stone-900 mb-2">Terms of Service</h1>
        <p className="text-stone-500 text-sm mb-8">Last updated: 12-06-2026</p>

        <div className="bg-white rounded-2xl border border-stone-200 p-8 space-y-8">
          
          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">1. Terms</h2>
            <p className="text-stone-600 leading-relaxed">
              By accessing and using this website and FoodSavo platform, you accept and agree to be bound by the terms and provision of this agreement. If you do not agree to abide by the above, please do not use this service.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">2. Use License</h2>
            <p className="text-stone-600 leading-relaxed mb-4">
              Permission is granted to temporarily download one copy of the materials (information or software) on FoodSavo's platform for personal, non-commercial transitory viewing only. This is the grant of a license, not a transfer of title, and under this license you may not:
            </p>
            <ul className="list-disc list-inside text-stone-600 space-y-2">
              <li>Modifying or copying the materials</li>
              <li>Using the materials for any commercial purpose or for any public display</li>
              <li>Attempting to decompile or reverse engineer any software contained on the platform</li>
              <li>Removing any copyright or other proprietary notations from the materials</li>
              <li>Transferring the materials to another person or "mirroring" the materials on any other server</li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">3. Disclaimer</h2>
            <p className="text-stone-600 leading-relaxed">
              The materials on FoodSavo's platform are provided on an 'as is' basis. FoodSavo makes no warranties, expressed or implied, and hereby disclaims and negates all other warranties including, without limitation, implied warranties or conditions of merchantability, fitness for a particular purpose, or non-infringement of intellectual property or other violation of rights.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">4. Limitations</h2>
            <p className="text-stone-600 leading-relaxed">
              In no event shall FoodSavo or its suppliers be liable for any damages (including, without limitation, damages for loss of data or profit, or due to business interruption) arising out of the use or inability to use the materials on FoodSavo's platform, even if FoodSavo or an authorized representative has been notified orally or in writing of the possibility of such damage.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">5. Accuracy of Materials</h2>
            <p className="text-stone-600 leading-relaxed">
              The materials appearing on FoodSavo's platform could include technical, typographical, or photographic errors. FoodSavo does not warrant that any of the materials on its platform are accurate, complete, or current. FoodSavo may make changes to the materials contained on its platform at any time without notice.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">6. Links</h2>
            <p className="text-stone-600 leading-relaxed">
              FoodSavo has not reviewed all of the sites linked to its website and is not responsible for the contents of any such linked site. The inclusion of any link does not imply endorsement by FoodSavo of the site. Use of any such linked website is at the user's own risk.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">7. Modifications</h2>
            <p className="text-stone-600 leading-relaxed">
              FoodSavo may revise these terms of service for its platform at any time without notice. By using this platform, you are agreeing to be bound by the then current version of these terms of service.
            </p>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">8. Fees, Taxes and Payment</h2>
            <ul className="list-disc list-inside text-stone-600 space-y-2 leading-relaxed">
              <li>Plans are priced per location, per month or per year. All prices shown on the website and in the plan list exclude taxes.</li>
              <li>
                Applicable taxes are added when you pay. The payment screen shows the plan price, each tax and the total to pay, and
                the total is the amount you must send.
              </li>
              <li>
                United States: sales tax is added where FoodSavo is required to collect it for your billing state. Customers
                elsewhere in the US pay the plan price with no sales tax added, and are responsible for any use tax that applies to them.
              </li>
              <li>
                India: GST is added at the applicable rate (currently 18%) when FoodSavo is registered for GST, as CGST and SGST
                for customers in the same state as FoodSavo&apos;s registration, or IGST otherwise. The state of your first
                location in Settings is used, so keep it correct.
              </li>
              <li>
                US customers pay through PayPal (PayPal account or card) and customers in India pay through Razorpay (UPI,
                card, netbanking or wallet). A plan starts or renews once the payment provider confirms the full amount.
                Payments made outside the checkout are confirmed by FoodSavo staff. Payment requests expire if they are not paid.
              </li>
              <li>
                Plans do not renew automatically. You can stop renewal at any time and keep access until the end of the period you
                paid for. Refunds, including any tax charged on them, follow the Refund Policy.
              </li>
              <li>FoodSavo may change prices for future periods. Changes never affect a period you have already paid for.</li>
            </ul>
          </section>

          <section>
            <h2 className="text-2xl font-bold text-stone-900 mb-4">9. Governing Law</h2>
            <p className="text-stone-600 leading-relaxed">
              For customers in the United States, these terms are governed by the laws of the United States. For customers in
              India, these terms are governed by the laws of India, including the Information Technology Act, 2000 and the
              Consumer Protection Act, 2019 where they apply. Nothing in these terms limits rights you have under the
              consumer-protection laws of your own country.
            </p>
          </section>

        </div>
      </div>
    </div>
  );
}
