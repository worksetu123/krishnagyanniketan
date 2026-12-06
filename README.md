# Sundari: Where Style Meets Luxury

E-commerce site for Sundari, Marwari Bazar, Samastipur (Instagram: @sundari_samastipur).
Next.js (App Router) + TypeScript + Tailwind + next-intl + Supabase + Razorpay.

## Setup

1. `npm install`
2. `cp .env.example .env.local` and fill in the values (Supabase and Razorpay in test mode first)
3. `npm run dev` then open http://localhost:3000/en
4. Check: `npm run typecheck && npm run build`

## Build stages

- [x] 1. Setup, theme, i18n skeleton, layout
- [ ] 2. Database (Supabase migrations, RLS, 12 seed products)
- [ ] 3. Customer pages (+ 3D: 360° viewer, 3D logo, scroll effects)
- [ ] 4. Cart, wishlist, OTP, checkout, Razorpay, COD, notifications
- [ ] 5. Admin panel
- [ ] 6. All 11 languages, auto-translate, SEO, PWA polish, deploy notes

## Languages

`messages/<locale>.json`. English and Hindi are filled; others fall back to English
until translated (Stage 6). Urdu renders right-to-left automatically.

## Folders

- `app/[locale]` customer pages · `app/admin` admin (Stage 5) · `components` shared UI
- `i18n` routing and request config · `messages` translations · `lib` helpers
- `supabase/migrations` SQL schema (Stage 2)
