# Real-device test checklist

Automated tests, browser tests and Expo web cover most of Admiro, but some features only work on a real phone
with real services. Run this list on **one Android phone and one iPhone** (a development build, not Expo Go,
for push) before each release. Mark each line ✅ / ❌ and note the phone model and OS version.

Phones tested: ______________________  App build: __________  API: __________

## 1. Voice
- [ ] Chat → mic button asks for microphone permission the first time; "Don't allow" shows a clear message.
- [ ] Recording English, Marathi and Hindi questions (5–15 s) gives a correct transcript and answer.
- [ ] Recording in a noisy room or with Bluetooth earphones still works or shows a helpful error.
- [ ] Read-aloud (speaker button) speaks en / mr / hi answers; stops when leaving the screen.
- [ ] Voice mode keeps working after the app is backgrounded and reopened.

## 2. PDF and document picker
- [ ] Upload a real MHT-CET scorecard PDF from Files / Google Drive / Downloads → profile autofill suggestion appears.
- [ ] Upload a photo (camera) and a scanned PDF of a certificate → document checker result appears.
- [ ] Upload a CAP seat-allotment letter → Seat allotment advice screen is prefilled.
- [ ] Files over the size limit and non-PDF files are rejected with a clear message.
- [ ] "College report PDF", option-form CSV and the parent's report download and open on the phone.

## 3. Payments (live Razorpay, small real amount, then refund)
- [ ] Checkout opens; UPI, card and net-banking each complete.
- [ ] After paying, the plan is active without restarting the app; "Check again" works if the app was killed mid-payment.
- [ ] Cancelled / failed payment leaves the plan inactive and shows a message.
- [ ] Webhook arrives (server log) and the payment shows once in the admin insights.
- [ ] Referral: a friend signs up with your code and pays → both accounts get the extra days exactly once.

## 4. CAP alerts (push)
- [ ] Tools → "Turn on alerts" asks for permission; the token appears in `push_tokens` for that user.
- [ ] An admin adds/revises a CAP event → a push arrives within a minute (app closed, and app open).
- [ ] Tapping the push opens the app; the message is in Notifications.
- [ ] Deadline reminder arrives once (not repeated after restart) two days before a deadline.
- [ ] Turning notifications off in phone settings stops pushes; the app shows the "blocked" note.

## 5. Option form, allotment, college details
- [ ] "Build for me" returns a dream / target / safe list; reorder, remove, add, check and save all work by touch.
- [ ] Chance % shows on college cards and details; distance from home appears once the district is set.
- [ ] Website / phone / hostel links open in the browser / dialler.

## 6. Parent view and WhatsApp
- [ ] Student creates a parent code and shares it via WhatsApp/SMS; parent signs up on another phone, enters it and sees progress.
- [ ] Student removes the parent → parent loses access.
- [ ] WhatsApp: get link code → "Open WhatsApp" opens the chat with `LINK 123456` filled in → reply confirms linking.
- [ ] Ask an English, Marathi and Hindi question on WhatsApp → answers arrive in that language within ~20 s.
- [ ] An unlinked number and a number whose plan expired get the right reply.

## 7. General
- [ ] Small phone (≈360 dp wide) and large phone: no clipped text in mr/hi; tab bar stays visible in chat.
- [ ] Slow 3G / airplane mode: banners and retries behave; nothing hangs forever.
- [ ] Android back button and iOS swipe-back work on every new screen.
- [ ] Log out → log in as another student: no data from the previous account is shown.
