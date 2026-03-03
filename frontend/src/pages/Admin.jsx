import { useState, useEffect } from "react";
import axios from "axios";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import {
  Users, Database, Mail, Target, Zap, Eye,
  Loader2, CheckCircle2, AlertCircle, Shield, ArrowLeft
} from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

function AdminStatCard({ label, value, loading, bg, children }) {
  return (
    <Card className="border border-slate-200" data-testid={`admin-stat-${label.toLowerCase().replace(/\s+/g, '-')}`}>
      <CardContent className="p-5">
        <div className="flex items-start justify-between mb-3">
          <div className={`w-10 h-10 ${bg} rounded-xl flex items-center justify-center`}>{children}</div>
        </div>
        {loading ? (
          <div className="h-8 w-16 bg-slate-100 rounded animate-pulse mb-1" />
        ) : (
          <div className="text-3xl font-bold text-slate-900">{(value || 0).toLocaleString()}</div>
        )}
        <div className="text-sm font-semibold text-slate-700 mt-1">{label}</div>
      </CardContent>
    </Card>
  );
}

function IntegrationDot({ active }) {
  return active
    ? <CheckCircle2 className="w-3.5 h-3.5 text-green-500" />
    : <AlertCircle className="w-3.5 h-3.5 text-slate-300" />;
}

export default function Admin() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [loadingStats, setLoadingStats] = useState(true);
  const [loadingUsers, setLoadingUsers] = useState(true);
  const [activityDialog, setActivityDialog] = useState(null);
  const [activity, setActivity] = useState(null);
  const [loadingActivity, setLoadingActivity] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = () => {
    axios.get(`${API}/admin/stats`)
      .then(r => setStats(r.data))
      .catch(() => toast.error("Failed to load admin stats"))
      .finally(() => setLoadingStats(false));

    axios.get(`${API}/admin/users`)
      .then(r => setUsers(r.data))
      .catch(() => toast.error("Failed to load users"))
      .finally(() => setLoadingUsers(false));
  };

  const viewActivity = async (u) => {
    setActivityDialog(u);
    setLoadingActivity(true);
    setActivity(null);
    try {
      const r = await axios.get(`${API}/admin/users/${u.id}/activity`);
      setActivity(r.data);
    } catch {
      toast.error("Failed to load user activity");
    } finally {
      setLoadingActivity(false);
    }
  };

  if (user?.role !== "admin") {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center">
          <Shield className="w-12 h-12 text-slate-200 mx-auto mb-3" />
          <p className="text-slate-500 font-medium">Admin access required</p>
        </div>
      </div>
    );
  }

  const s = stats || {};

  return (
    <div className="p-8 fade-in">
      <div className="mb-8">
        <div className="flex items-center gap-2 mb-1">
          <Shield className="w-5 h-5 text-blue-600" />
          <h1 className="text-3xl font-bold text-slate-900">Admin Panel</h1>
        </div>
        <p className="text-slate-500">Monitor platform activity and user management</p>
      </div>

      {/* System Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4 mb-8">
        <AdminStatCard label="Total Users" value={s.total_users} loading={loadingStats} bg="bg-blue-50">
          <Users className="w-5 h-5 text-blue-600" />
        </AdminStatCard>
        <AdminStatCard label="Total Leads" value={s.total_leads} loading={loadingStats} bg="bg-green-50">
          <Database className="w-5 h-5 text-green-600" />
        </AdminStatCard>
        <AdminStatCard label="Total Sequences" value={s.total_sequences} loading={loadingStats} bg="bg-purple-50">
          <Zap className="w-5 h-5 text-purple-600" />
        </AdminStatCard>
        <AdminStatCard label="Total Campaigns" value={s.total_campaigns} loading={loadingStats} bg="bg-orange-50">
          <Target className="w-5 h-5 text-orange-600" />
        </AdminStatCard>
        <AdminStatCard label="Emails Sent" value={s.total_emails_sent} loading={loadingStats} bg="bg-slate-100">
          <Mail className="w-5 h-5 text-slate-600" />
        </AdminStatCard>
      </div>

      {/* Users Table */}
      <Card className="border border-slate-200">
        <CardHeader className="pb-3">
          <CardTitle className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Users className="w-4 h-4" /> All Users
            {!loadingUsers && <Badge variant="secondary" className="ml-2">{users.length}</Badge>}
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {loadingUsers ? (
            <div className="flex items-center justify-center py-12"><Loader2 className="w-6 h-6 animate-spin text-slate-400" /></div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm" data-testid="admin-users-table">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50">
                    <th className="text-left p-3 text-xs font-semibold text-slate-500">User</th>
                    <th className="text-left p-3 text-xs font-semibold text-slate-500">Role</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Leads</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Sequences</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Campaigns</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Integrations</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Joined</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {users.map(u => (
                    <tr key={u.id} className="border-b border-slate-100 hover:bg-slate-50" data-testid={`admin-user-${u.id}`}>
                      <td className="p-3">
                        <div className="font-medium text-slate-900 text-sm">{u.full_name || "—"}</div>
                        <div className="text-xs text-slate-500">{u.email}</div>
                      </td>
                      <td className="p-3">
                        <Badge variant="outline" className={`text-xs ${u.role === "admin" ? "border-blue-200 text-blue-700 bg-blue-50" : "border-slate-200 text-slate-500"}`}>
                          {u.role}
                        </Badge>
                      </td>
                      <td className="p-3 text-center font-medium text-slate-700">{u.leads_count}</td>
                      <td className="p-3 text-center font-medium text-slate-700">{u.sequences_count}</td>
                      <td className="p-3 text-center font-medium text-slate-700">{u.campaigns_count}</td>
                      <td className="p-3">
                        <div className="flex items-center justify-center gap-2">
                          <span className="flex items-center gap-0.5 text-xs" title="Apollo.io"><IntegrationDot active={u.has_apollo} />A</span>
                          <span className="flex items-center gap-0.5 text-xs" title="Hunter.io"><IntegrationDot active={u.has_hunter} />H</span>
                          <span className="flex items-center gap-0.5 text-xs" title="SendGrid"><IntegrationDot active={u.has_sendgrid} />S</span>
                        </div>
                      </td>
                      <td className="p-3 text-center text-xs text-slate-500">
                        {u.created_at ? new Date(u.created_at).toLocaleDateString() : "—"}
                      </td>
                      <td className="p-3 text-center">
                        <Button variant="outline" size="sm" className="gap-1 text-xs h-7" onClick={() => viewActivity(u)} data-testid={`view-activity-${u.id}`}>
                          <Eye className="w-3 h-3" /> Activity
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Activity Dialog */}
      <Dialog open={!!activityDialog} onOpenChange={v => { if (!v) setActivityDialog(null); }}>
        <DialogContent className="sm:max-w-2xl max-h-[85vh] overflow-hidden flex flex-col" data-testid="activity-dialog">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <Eye className="w-4 h-4 text-blue-600" />
              {activityDialog?.full_name || activityDialog?.email}
            </DialogTitle>
            <DialogDescription className="text-xs text-slate-500">
              View this user's leads, sequences, and campaigns
            </DialogDescription>
          </DialogHeader>

          <div className="flex-1 overflow-y-auto space-y-6">
            {loadingActivity ? (
              <div className="flex items-center justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-slate-400" /></div>
            ) : activity ? (
              <>
                {/* Recent Leads */}
                <div>
                  <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5">
                    <Database className="w-3.5 h-3.5 text-green-600" /> Recent Leads ({activity.recent_leads?.length || 0})
                  </h3>
                  {activity.recent_leads?.length > 0 ? (
                    <div className="border border-slate-200 rounded-lg overflow-hidden">
                      <table className="w-full text-xs">
                        <thead><tr className="bg-slate-50 border-b">
                          <th className="p-2 text-left text-slate-500">Name</th>
                          <th className="p-2 text-left text-slate-500">Email</th>
                          <th className="p-2 text-left text-slate-500">Company</th>
                          <th className="p-2 text-left text-slate-500">Source</th>
                        </tr></thead>
                        <tbody>
                          {activity.recent_leads.map(l => (
                            <tr key={l.id} className="border-b border-slate-100">
                              <td className="p-2 text-slate-800">{l.name || "—"}</td>
                              <td className="p-2 text-slate-600 font-mono">{l.email || "—"}</td>
                              <td className="p-2 text-slate-600">{l.company || "—"}</td>
                              <td className="p-2"><Badge variant="outline" className="text-xs">{l.source}</Badge></td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : <p className="text-xs text-slate-400">No leads saved yet</p>}
                </div>

                {/* Sequences */}
                <div>
                  <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5">
                    <Zap className="w-3.5 h-3.5 text-purple-600" /> Sequences ({activity.sequences?.length || 0})
                  </h3>
                  {activity.sequences?.length > 0 ? (
                    <div className="space-y-1.5">
                      {activity.sequences.map(s => (
                        <div key={s.id} className="flex items-center justify-between bg-slate-50 rounded-lg p-2.5 text-xs">
                          <span className="font-medium text-slate-800">{s.name}</span>
                          <span className="text-slate-500">{s.steps_count} steps</span>
                        </div>
                      ))}
                    </div>
                  ) : <p className="text-xs text-slate-400">No sequences created</p>}
                </div>

                {/* Campaigns */}
                <div>
                  <h3 className="text-sm font-semibold text-slate-800 mb-2 flex items-center gap-1.5">
                    <Target className="w-3.5 h-3.5 text-orange-600" /> Campaigns ({activity.campaigns?.length || 0})
                  </h3>
                  {activity.campaigns?.length > 0 ? (
                    <div className="border border-slate-200 rounded-lg overflow-hidden">
                      <table className="w-full text-xs">
                        <thead><tr className="bg-slate-50 border-b">
                          <th className="p-2 text-left text-slate-500">Campaign</th>
                          <th className="p-2 text-center text-slate-500">Status</th>
                          <th className="p-2 text-center text-slate-500">Leads</th>
                          <th className="p-2 text-center text-slate-500">Sent</th>
                          <th className="p-2 text-center text-slate-500">Positive</th>
                        </tr></thead>
                        <tbody>
                          {activity.campaigns.map(c => (
                            <tr key={c.id} className="border-b border-slate-100">
                              <td className="p-2">
                                <div className="font-medium text-slate-800">{c.name}</div>
                                <div className="text-slate-400">{c.sequence_name}</div>
                              </td>
                              <td className="p-2 text-center">
                                <Badge variant="outline" className={`text-xs ${c.status === "running" ? "text-green-700 bg-green-50 border-green-200" : "text-slate-500"}`}>{c.status}</Badge>
                              </td>
                              <td className="p-2 text-center text-slate-700">{c.leads_count}</td>
                              <td className="p-2 text-center text-slate-700">{c.total_emails}</td>
                              <td className="p-2 text-center">
                                {c.positive_count > 0
                                  ? <span className="text-green-700 font-bold">{c.positive_count}</span>
                                  : <span className="text-slate-300">0</span>}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : <p className="text-xs text-slate-400">No campaigns created</p>}
                </div>
              </>
            ) : null}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
