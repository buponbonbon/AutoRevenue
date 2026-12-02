# AutoRevenue Static Site Factory & Templates (v1.0)

## Quick Start (Site Factory)
1. Copy `config.example.json` to `my-site.json` and edit `brand_name`, `tagline`, `accent_color` (hex), `contact_email`, and `checkout_url` (`https://...` or `""`).
2. Run:
   ```bash
   python build_site.py templates/01-coffee-roastery/index.html my-site.json dist_site/index.html
   ```
3. Upload `dist_site/` to **Cloudflare Pages** ($0/month hosting, no backend required).
