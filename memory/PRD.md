# B2B Sales Leads App - PRD

## Problem Statement
Build a B2B Sales leads app where users input Country, number of employees, Person details (CEO, CFO, Founder, Co-founder, HR, Procurement head, Travel head) and sector (IT, automobiles, pharma, etc.), and it provides email, mobile phone number and LinkedIn URL of key contacts. Download leads feature. 2nd tab: cold outreach with editable mail sequences, bulk sending. Favorable responses marked with green indicator.

## User Choices
- **Lead Sources**: Apollo.io + Hunter.io with in-app API key configuration (user may add one or both)
- **Email Delivery**: SendGrid (in-app key configuration)
- **AI**: Google Gemini Flash (via Emergent LLM key) 
- **Auth**: Email/password JWT login
- **Theme**: Light clean professional
- **Admin**: kasimrahim@gmail.com designated as admin with user monitoring

## Architecture
- **Frontend**: React + Tailwind CSS + shadcn/ui
- **Backend**: FastAPI + MongoDB
- **Database**: b2b_sales_leads (MongoDB)

## Core Features Implemented

### Authentication (2026-03-03)
- JWT-based email/password login and registration
- Protected routes with automatic redirect
- Role-based access (admin/user)

### Admin Panel (2026-03-03)
- Admin role for kasimrahim@gmail.com (auto-assigned on login)
- System-wide stats: total users, leads, sequences, campaigns, emails sent
- Users table with activity counts, integration status (A/H/S indicators)
- User activity dialog: view any user's leads, sequences, campaigns
- Admin-only endpoints with 403 for non-admin users
- Admin nav link only visible to admin users

### Lead Search Page (2026-03-03)
- **Search Tab**: Apollo.io + Hunter.io source toggle
  - Apollo filters: Country, Company Size, Job Titles (checkboxes), Sector
  - Hunter.io: Company domain or company name search
  - Results table with checkboxes, Email/Phone/LinkedIn columns
  - Export CSV from search results, Bulk save selected leads
- **Saved Leads Tab**: View/manage saved leads with filter/delete/export

### Cold Outreach Page (2026-03-03)
- **Sequence Editor**: Multi-step email sequences with AI generation (Gemini)
- **Campaigns Tab**: Create campaign with sequence + leads, bulk send via SendGrid
- **Response Tracking**: Step progress, green indicator for positive responses, email opens/clicks

### Settings Page (2026-03-03)
- Apollo.io, Hunter.io, SendGrid API key management (masked display)
- Webhook URL for SendGrid event tracking
- Auto-send scheduler status

### Dashboard (2026-03-03)
- Stats overview, Quick actions, Getting Started guide

## Performance Fixes (2026-03-03)
- Fixed N+1 query in create_campaign (batch fetch leads with $in)
- Fixed N+1 query in auto_send_scheduled_emails (batch fetch users/settings/sequences)

## API Endpoints
- POST /api/auth/register, POST /api/auth/login, GET /api/auth/me
- GET/PUT /api/settings
- POST /api/leads/search/apollo, POST /api/leads/search/hunter
- GET /api/leads, POST /api/leads, POST /api/leads/bulk-save, DELETE /api/leads/{id}
- GET /api/leads/export/csv, POST /api/leads/import/csv, GET /api/leads/csv-template
- GET/POST /api/sequences, PUT/DELETE /api/sequences/{id}
- POST /api/sequences/ai-generate
- GET/POST /api/campaigns, DELETE /api/campaigns/{id}
- GET /api/campaigns/{id}/leads, POST /api/campaigns/{id}/send
- POST /api/campaigns/{id}/leads/{id}/mark-positive, POST /api/campaigns/{id}/leads/{id}/unmark-positive
- GET /api/dashboard/stats
- GET /api/admin/stats, GET /api/admin/users, GET /api/admin/users/{id}/activity
- POST /api/webhooks/sendgrid

## MongoDB Collections
- users (with role field), user_settings, saved_leads, sequences, campaigns, campaign_leads

## Test Credentials
- Admin: kasimrahim@gmail.com / admin123
- User: test@test.com / test123

## Completed (P0)
- [x] Auth (register/login/JWT with roles)
- [x] Admin panel with user monitoring
- [x] Lead search (Apollo.io + Hunter.io)
- [x] Saved leads management (CRUD + CSV export/import)
- [x] Email sequence editor (multi-step + AI generate)
- [x] Campaigns (create + bulk send via SendGrid)
- [x] Response tracking (mark positive + green indicator)
- [x] Settings (API key management)
- [x] Dashboard (stats overview)
- [x] Auto-send scheduler (APScheduler every 30 min)
- [x] Email open/click tracking via SendGrid webhooks
- [x] N+1 query performance fixes

## P1 - Next Actions
- [ ] Campaign analytics dashboard (response rate, open rate)
- [ ] Lead enrichment (AI-powered additional info lookup)
- [ ] Email template library (pre-built industry templates)

## P2 - Future
- [ ] CRM integrations (Salesforce, HubSpot)
- [ ] LinkedIn profile scraping
- [ ] Domain verification for SendGrid
- [ ] A/B testing for email subjects
- [ ] Unsubscribe management
- [ ] Team collaboration (multi-user workspaces)
- [ ] Deploy application
