import { useState, useEffect } from "react";
import axios from "axios";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Eye, EyeOff, CheckCircle2, AlertCircle, Save, Loader2, Key } from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

export default function Settings() {
  const [settings, setSettings] = useState(null);
  const [apolloKey, setApolloKey] = useState("");
  const [hunterKey, setHunterKey] = useState("");
  const [sendgridKey, setSendgridKey] = useState("");
  const [senderEmail, setSenderEmail] = useState("");
  const [showApollo, setShowApollo] = useState(false);
  const [showHunter, setShowHunter] = useState(false);
  const [showSendgrid, setShowSendgrid] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get(`${API}/settings`)
      .then(r => setSettings(r.data))
      .catch(() => toast.error("Failed to load settings"))
      .finally(() => setLoading(false));
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await axios.put(`${API}/settings`, {
        apollo_api_key: apolloKey || null,
        hunter_api_key: hunterKey || null,
        sendgrid_api_key: sendgridKey || null,
        sendgrid_sender_email: senderEmail || null,
      });
      toast.success("Settings saved successfully");
      const r = await axios.get(`${API}/settings`);
      setSettings(r.data);
      setApolloKey(""); setHunterKey(""); setSendgridKey(""); setSenderEmail("");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 animate-spin text-slate-400" />
      </div>
    );
  }

  return (
    <div className="p-8 max-w-2xl fade-in">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">Settings</h1>
        <p className="text-slate-500 mt-1">Configure your API integrations</p>
      </div>

      {/* Status Overview */}
      <div className="grid grid-cols-3 gap-3 mb-8">
        {[
          { key: "apollo", name: "Apollo.io", status: settings?.has_apollo },
          { key: "hunter", name: "Hunter.io", status: settings?.has_hunter },
          { key: "sendgrid", name: "SendGrid", status: settings?.has_sendgrid },
        ].map(({ key, name, status }) => (
          <div key={key} className={`flex items-center gap-2.5 p-3 rounded-xl border ${status ? "bg-green-50 border-green-200" : "bg-slate-50 border-slate-200"}`} data-testid={`api-status-${key}`}>
            <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${status ? "bg-green-100" : "bg-slate-200"}`}>
              <Key className={`w-4 h-4 ${status ? "text-green-700" : "text-slate-400"}`} />
            </div>
            <div>
              <div className="text-xs font-semibold text-slate-800">{name}</div>
              <div className={`text-xs ${status ? "text-green-600" : "text-slate-400"}`}>
                {status ? "Configured" : "Not set"}
              </div>
            </div>
            {status
              ? <CheckCircle2 className="w-4 h-4 text-green-500 ml-auto" />
              : <AlertCircle className="w-4 h-4 text-slate-300 ml-auto" />
            }
          </div>
        ))}
      </div>

      <Card className="border border-slate-200">
        <CardHeader className="pb-4">
          <CardTitle className="text-base">API Keys</CardTitle>
          <CardDescription className="text-xs">
            Enter new values to update. Leave blank to keep existing keys. Keys are masked after saving.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">

          {/* Apollo.io */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Apollo.io</h3>
                <p className="text-xs text-slate-400">Lead search by job title, country, industry</p>
              </div>
              {settings?.has_apollo && (
                <Badge className="bg-green-100 text-green-700 border-green-200 text-xs font-mono">
                  {settings.apollo_api_key_masked}
                </Badge>
              )}
            </div>
            <div className="space-y-1.5">
              <Label className="text-sm font-medium text-slate-700">API Key</Label>
              <div className="relative">
                <Input
                  type={showApollo ? "text" : "password"}
                  placeholder="Enter new Apollo.io API key..."
                  value={apolloKey}
                  onChange={e => setApolloKey(e.target.value)}
                  className="pr-10 font-mono text-sm"
                  data-testid="apollo-key-input"
                />
                <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600" onClick={() => setShowApollo(!showApollo)}>
                  {showApollo ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <p className="text-xs text-slate-400">Get your key at: app.apollo.io/#/settings/integrations/api</p>
            </div>
          </div>

          <Separator />

          {/* Hunter.io */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">Hunter.io</h3>
                <p className="text-xs text-slate-400">Email finder by company domain</p>
              </div>
              {settings?.has_hunter && (
                <Badge className="bg-green-100 text-green-700 border-green-200 text-xs font-mono">
                  {settings.hunter_api_key_masked}
                </Badge>
              )}
            </div>
            <div className="space-y-1.5">
              <Label className="text-sm font-medium text-slate-700">API Key</Label>
              <div className="relative">
                <Input
                  type={showHunter ? "text" : "password"}
                  placeholder="Enter new Hunter.io API key..."
                  value={hunterKey}
                  onChange={e => setHunterKey(e.target.value)}
                  className="pr-10 font-mono text-sm"
                  data-testid="hunter-key-input"
                />
                <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600" onClick={() => setShowHunter(!showHunter)}>
                  {showHunter ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <p className="text-xs text-slate-400">Get your key at: hunter.io/api-keys</p>
            </div>
          </div>

          <Separator />

          {/* SendGrid */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">SendGrid</h3>
                <p className="text-xs text-slate-400">Bulk email sending for cold outreach</p>
              </div>
              {settings?.has_sendgrid && (
                <Badge className="bg-green-100 text-green-700 border-green-200 text-xs font-mono">
                  {settings.sendgrid_api_key_masked}
                </Badge>
              )}
            </div>
            <div className="space-y-1.5">
              <Label className="text-sm font-medium text-slate-700">API Key</Label>
              <div className="relative">
                <Input
                  type={showSendgrid ? "text" : "password"}
                  placeholder="Enter new SendGrid API key..."
                  value={sendgridKey}
                  onChange={e => setSendgridKey(e.target.value)}
                  className="pr-10 font-mono text-sm"
                  data-testid="sendgrid-key-input"
                />
                <button type="button" className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600" onClick={() => setShowSendgrid(!showSendgrid)}>
                  {showSendgrid ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
              <p className="text-xs text-slate-400">Get your key at: app.sendgrid.com/settings/api_keys (Full Access)</p>
            </div>
            <div className="space-y-1.5">
              <Label className="text-sm font-medium text-slate-700">Verified Sender Email</Label>
              <Input
                type="email"
                placeholder="outreach@yourcompany.com"
                value={senderEmail}
                onChange={e => setSenderEmail(e.target.value)}
                data-testid="sendgrid-email-input"
              />
              {settings?.sendgrid_sender_email && (
                <p className="text-xs text-slate-400">Current: <span className="font-medium">{settings.sendgrid_sender_email}</span></p>
              )}
              <p className="text-xs text-slate-400">This email must be verified in your SendGrid account</p>
            </div>
          </div>

          <div className="pt-2">
            <Button className="bg-blue-600 hover:bg-blue-700 text-white gap-2" onClick={handleSave} disabled={saving} data-testid="save-settings-btn">
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
              {saving ? "Saving..." : "Save Settings"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card className="border border-slate-200 mt-6">
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">AI Email Generation</CardTitle>
          <CardDescription className="text-xs">
            Powered by Google Gemini Flash. Available in the Cold Outreach tab. No additional key required.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-green-500" />
            <span className="text-sm text-slate-700">Gemini AI configured and ready</span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
