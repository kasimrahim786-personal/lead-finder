# B2B Sales Leads App - PRD

## Problem Statement
Build a B2B Sales leads app where users input Country, number of employees, Person details (CEO, CFO, Founder, Co-founder, HR, Procurement head, Travel head) and sector (IT, automobiles, pharma, etc.), and it provides email, mobile phone number and LinkedIn URL of key contacts. Download leads feature. 2nd tab: cold outreach with editable mail sequences, bulk sending. Favorable responses marked with green indicator.

## User Choices
- **Lead Sources**: Apollo.io + Hunter.io with in-app API key configuration
- **Email Delivery**: SendGrid (in-app key configuration)
- **AI**: Google Gemini Flash (via Emergent LLM key) 
- **Auth**: Email/password JWT login
- **Theme**: Light clean professional

## Architecture
- **Frontend**: React + Tailwind CSS + shadcn/ui
- **Backend**: FastAPI + MongoDB
- **Database**: b2b_sales_leads (MongoDB)

## Core Features Implemented

### Authentication (2026-03-03)
- JWT-based email/password login and registration
- Protected routes with automatic redirect

### Lead Search Page (2026-03-03)
- **Search Tab**: Apollo.io + Hunter.io source toggle
  - Apollo filters: Country, Company Size (7 ranges), Job Titles (checkboxes), Sector
  - Hunter.io: Company domain or company name search
  - Results table with checkboxes, Email/Phone/LinkedIn columns
  - Export CSV from search results
  - Bulk save selected leads to database
- **Saved Leads Tab**: View/manage saved leads
  - Filter/search leads
  - Delete individual or bulk delete
  - Export filtered leads or all leads as CSV

### Cold Outreach Page (2026-03-03)
- **Sequence Editor**: Create/edit multi-step email sequences
  - Steps with Subject, Body, Delay (days between emails)
  - Add/remove steps
  - **AI Generate**: Gemini Flash generates 3-step sequences by sector + job title
  - Save/delete sequences
- **Campaigns Tab**: Manage outreach campaigns
  - Create campaign: attach sequence + select leads from saved database
  - Send bulk emails via SendGrid (per current step)
  - Campaign stats: leads count, emails sent, positive responses
  - **Response Tracking**: Track dialog shows each lead's status
    - Step progress indicators (dots)
    - Green indicator for positive responses
    - Mark/unmark positive response per lead
    - Last sent date display

### Settings Page (2026-03-03)
- Apollo.io API key (masked, show/hide toggle)
- Hunter.io API key (masked, show/hide toggle)
- SendGrid API key + sender email (masked)
- Status indicators: Configured/Not set per integration

### Dashboard (2026-03-03)
- Stats: Saved Leads, Email Sequences, Campaigns, Emails Sent, Positive Responses
- Quick action cards: Search Leads, Start Outreach, Configure APIs
- Getting Started guide (5 steps)

## API Endpoints
- POST /api/auth/register, POST /api/auth/login, GET /api/auth/me
- GET/PUT /api/settings
- POST /api/leads/search/apollo, POST /api/leads/search/hunter
- GET /api/leads, POST /api/leads, POST /api/leads/bulk-save, DELETE /api/leads/{id}
- GET /api/leads/export/csv
- GET/POST /api/sequences, PUT/DELETE /api/sequences/{id}
- POST /api/sequences/ai-generate
- GET/POST /api/campaigns, DELETE /api/campaigns/{id}
- GET /api/campaigns/{id}/leads
- POST /api/campaigns/{id}/send
- POST /api/campaigns/{id}/leads/{id}/mark-positive
- POST /api/campaigns/{id}/leads/{id}/unmark-positive
- GET /api/dashboard/stats

## MongoDB Collections
- users, user_settings, saved_leads, sequences, campaigns, campaign_leads

## Test Credentials
- Email: test@test.com / Password: test123

## P0 - Completed
- [x] Auth (register/login/JWT)
- [x] Lead search (Apollo.io + Hunter.io)
- [x] Saved leads management (CRUD + CSV export)
- [x] Email sequence editor (multi-step + AI generate)
- [x] Campaigns (create + bulk send via SendGrid)
- [x] Response tracking (mark positive + green indicator)
- [x] Settings (API key management)
- [x] Dashboard (stats overview)
- [x] CSV Import with template download (2026-03-03)
- [x] Auto-send scheduler - APScheduler every 30 min (2026-03-03)
- [x] Email open/click tracking via SendGrid webhooks (2026-03-03)
- [x] Campaign tracking dialog with Opens/Clicks columns (2026-03-03)
- [x] Webhook URL in Settings with setup instructions (2026-03-03)

## P1 - Next Actions
- [ ] Email open/click tracking via SendGrid webhooks
- [ ] Follow-up scheduling (auto-send next sequence step after delay)
- [ ] Campaign analytics dashboard (response rate, open rate)
- [ ] Lead enrichment (AI-powered additional info lookup)
- [ ] Import leads from CSV file upload
- [ ] Team collaboration (multi-user workspaces)
- [ ] Email template library (pre-built industry templates)

## P2 - Future
- [ ] CRM integrations (Salesforce, HubSpot)
- [ ] LinkedIn profile scraping  
- [ ] Domain verification for SendGrid
- [ ] A/B testing for email subjects
- [ ] Unsubscribe management
