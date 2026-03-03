import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import { useAuth } from "@/context/AuthContext";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Users, Mail, TrendingUp, Target, Search, ArrowRight, Zap } from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

function StatCard({ label, value, loading, color, bg, desc, children }) {
  return (
    <Card className="border border-slate-200 card-hover" data-testid={`stat-${label.toLowerCase().replace(/\s+/g, '-')}`}>
      <CardContent className="p-5">
        <div className="flex items-start justify-between mb-3">
          <div className={`w-10 h-10 ${bg} rounded-xl flex items-center justify-center`}>
            {children}
          </div>
        </div>
        {loading ? (
          <div className="h-8 w-16 bg-slate-100 rounded animate-pulse mb-1" />
        ) : (
          <div className="text-3xl font-bold text-slate-900">{(value || 0).toLocaleString()}</div>
        )}
        <div className="text-sm font-semibold text-slate-700 mt-1">{label}</div>
        <div className="text-xs text-slate-400 mt-0.5">{desc}</div>
      </CardContent>
    </Card>
  );
}

function QuickAction({ onClick, bgColor, iconBg, label, sublabel, testId, children }) {
  return (
    <button
      onClick={onClick}
      className={`w-full flex items-center justify-between p-3.5 ${bgColor} rounded-xl group`}
      data-testid={testId}
    >
      <div className="flex items-center gap-3">
        <div className={`w-8 h-8 ${iconBg} rounded-lg flex items-center justify-center`}>
          {children}
        </div>
        <div className="text-left">
          <div className="text-sm font-semibold text-slate-900">{label}</div>
          <div className="text-xs text-slate-500">{sublabel}</div>
        </div>
      </div>
      <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-slate-600 transition-colors" />
    </button>
  );
}

const STEPS = [
  { step: 1, title: "Configure API Keys", desc: "Add your Apollo.io, Hunter.io, and SendGrid keys in Settings" },
  { step: 2, title: "Search for Leads", desc: "Filter by country, sector, job title, and company size" },
  { step: 3, title: "Save Leads", desc: "Select and save relevant leads to your database" },
  { step: 4, title: "Create Email Sequence", desc: "Build a multi-step outreach sequence (AI-assisted)" },
  { step: 5, title: "Launch Campaign", desc: "Send bulk emails and track positive responses" },
];

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get(`${API}/dashboard/stats`)
      .then(r => setStats(r.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const s = stats || {};

  return (
    <div className="p-8 fade-in">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">
          Good day, {user?.full_name?.split(" ")[0] || "there"}
        </h1>
        <p className="text-slate-500 mt-1">Here is your sales intelligence overview</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4 mb-8">
        <StatCard label="Saved Leads" value={s.total_leads} loading={loading} bg="bg-blue-50" desc="Total leads in database">
          <Users className="w-5 h-5 text-blue-600" />
        </StatCard>
        <StatCard label="Email Sequences" value={s.total_sequences} loading={loading} bg="bg-purple-50" desc="Active outreach sequences">
          <Zap className="w-5 h-5 text-purple-600" />
        </StatCard>
        <StatCard label="Campaigns" value={s.total_campaigns} loading={loading} bg="bg-orange-50" desc="Running campaigns">
          <Target className="w-5 h-5 text-orange-600" />
        </StatCard>
        <StatCard label="Emails Sent" value={s.emails_sent} loading={loading} bg="bg-slate-100" desc="Total emails delivered">
          <Mail className="w-5 h-5 text-slate-600" />
        </StatCard>
        <StatCard label="Positive Responses" value={s.positive_responses} loading={loading} bg="bg-green-50" desc="Interested prospects">
          <TrendingUp className="w-5 h-5 text-green-600" />
        </StatCard>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card className="border border-slate-200">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-semibold text-slate-900">Quick Actions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <QuickAction
              onClick={() => navigate("/leads")}
              bgColor="bg-blue-50 hover:bg-blue-100"
              iconBg="bg-blue-600"
              label="Search Leads"
              sublabel="Apollo.io and Hunter.io"
              testId="quick-search-leads"
            >
              <Search className="w-4 h-4 text-white" />
            </QuickAction>
            <QuickAction
              onClick={() => navigate("/outreach")}
              bgColor="bg-green-50 hover:bg-green-100"
              iconBg="bg-green-600"
              label="Start Outreach"
              sublabel="Create email sequences and campaigns"
              testId="quick-outreach"
            >
              <Mail className="w-4 h-4 text-white" />
            </QuickAction>
            <QuickAction
              onClick={() => navigate("/settings")}
              bgColor="bg-slate-50 hover:bg-slate-100"
              iconBg="bg-slate-700"
              label="Configure APIs"
              sublabel="Add Apollo, Hunter and SendGrid keys"
              testId="quick-settings"
            >
              <Target className="w-4 h-4 text-white" />
            </QuickAction>
          </CardContent>
        </Card>

        <Card className="border border-slate-200">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-semibold text-slate-900">Getting Started</CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="space-y-3">
              {STEPS.map(({ step, title, desc }) => (
                <div key={step} className="flex gap-3">
                  <div className="w-6 h-6 rounded-full bg-blue-100 text-blue-700 text-xs font-bold flex items-center justify-center flex-shrink-0 mt-0.5">
                    {step}
                  </div>
                  <div>
                    <div className="text-sm font-medium text-slate-800">{title}</div>
                    <div className="text-xs text-slate-500">{desc}</div>
                  </div>
                </div>
              ))}
            </ol>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
