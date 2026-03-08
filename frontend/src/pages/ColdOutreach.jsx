import { useState, useEffect } from "react";
import axios from "axios";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Checkbox } from "@/components/ui/checkbox";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";
import {
  Plus, Trash2, Save, Zap, Send, Mail, Users,
  CheckCircle2, Circle, TrendingUp, Loader2, Eye, AlertCircle, Clock,
  MailOpen, MousePointerClick
} from "lucide-react";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const SECTORS = ["IT / Technology", "Automobiles", "Pharma", "Banking / Finance", "Healthcare", "Manufacturing", "Retail", "Real Estate", "Telecom", "Energy", "Education", "Logistics", "Media", "Food & Beverage"];
const JOB_TITLES = ["CEO", "CFO", "Founder", "Co-founder", "HR", "Procurement Head", "Travel Head"];

function emptyStep(n) {
  return { step_number: n, subject: "", body: "", delay_days: n === 1 ? 0 : 3 };
}

function CampaignStatusBadge({ status }) {
  const styles = {
    draft: "border-slate-200 text-slate-500 bg-white",
    running: "border-green-200 text-green-700 bg-green-50",
    completed: "border-blue-200 text-blue-700 bg-blue-50",
  };
  return <Badge variant="outline" className={`text-xs ${styles[status] || styles.draft}`}>{status}</Badge>;
}

export default function ColdOutreach() {
  const [sequences, setSequences] = useState([]);
  const [selectedSeq, setSelectedSeq] = useState(null);
  const [editingSeq, setEditingSeq] = useState(null);
  const [isNew, setIsNew] = useState(false);
  const [campaigns, setCampaigns] = useState([]);
  const [savedLeads, setSavedLeads] = useState([]);
  const [loadingSeqs, setLoadingSeqs] = useState(true);
  const [loadingCampaigns, setLoadingCampaigns] = useState(true);
  const [savingSeq, setSavingSeq] = useState(false);
  const [sendingCampaign, setSendingCampaign] = useState(null);
  // AI
  const [aiDialog, setAiDialog] = useState(false);
  const [aiSector, setAiSector] = useState("");
  const [aiTitle, setAiTitle] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  // Campaign creation
  const [campaignDialog, setCampaignDialog] = useState(false);
  const [campaignName, setCampaignName] = useState("");
  const [campaignSeqId, setCampaignSeqId] = useState("");
  const [selectedLeadIds, setSelectedLeadIds] = useState(new Set());
  const [creatingCampaign, setCreatingCampaign] = useState(false);
  const [leadSearch, setLeadSearch] = useState("");
  // Tracking
  const [trackDialog, setTrackDialog] = useState(null);
  const [trackLeads, setTrackLeads] = useState([]);
  const [loadingTrack, setLoadingTrack] = useState(false);
  const [trackSeq, setTrackSeq] = useState(null);

  useEffect(() => {
    Promise.all([loadSequences(), loadCampaigns(), loadSavedLeads()]);
  }, []);

  const loadSequences = async () => {
    try { const r = await axios.get(`${API}/sequences`); setSequences(r.data); }
    catch { toast.error("Failed to load sequences"); }
    finally { setLoadingSeqs(false); }
  };

  const loadCampaigns = async () => {
    try { const r = await axios.get(`${API}/campaigns`); setCampaigns(r.data); }
    catch {} finally { setLoadingCampaigns(false); }
  };

  const loadSavedLeads = async () => {
    try { const r = await axios.get(`${API}/leads`); setSavedLeads(r.data); }
    catch {}
  };

  const newSequence = () => {
    setSelectedSeq(null); setIsNew(true);
    setEditingSeq({ name: "Untitled Sequence", steps: [emptyStep(1)] });
  };

  const selectSeq = (seq) => {
    setSelectedSeq(seq); setIsNew(false);
    setEditingSeq({ name: seq.name, steps: seq.steps.map(s => ({ ...s })) });
  };

  const addStep = () => setEditingSeq(e => ({ ...e, steps: [...e.steps, emptyStep(e.steps.length + 1)] }));

  const removeStep = (idx) => setEditingSeq(e => ({
    ...e, steps: e.steps.filter((_, i) => i !== idx).map((s, i) => ({ ...s, step_number: i + 1 }))
  }));

  const updateStep = (idx, field, val) => setEditingSeq(e => ({
    ...e, steps: e.steps.map((s, i) => i === idx ? { ...s, [field]: field === "delay_days" ? (parseInt(val) || 0) : val } : s)
  }));

  const saveSequence = async () => {
    if (!editingSeq?.name?.trim()) return toast.error("Sequence name is required");
    if (editingSeq.steps.some(s => !s.subject.trim() || !s.body.trim())) return toast.error("All steps need a subject and body");
    setSavingSeq(true);
    try {
      const payload = { name: editingSeq.name, steps: editingSeq.steps };
      let r;
      if (isNew) {
        r = await axios.post(`${API}/sequences`, payload);
        setSequences(s => [r.data, ...s]);
        setSelectedSeq(r.data); setIsNew(false);
        toast.success("Sequence created!");
      } else {
        r = await axios.put(`${API}/sequences/${selectedSeq._id}`, payload);
        setSequences(s => s.map(seq => seq._id === selectedSeq._id ? r.data : seq));
        setSelectedSeq(r.data);
        toast.success("Sequence saved!");
      }
    } catch (err) { toast.error(err?.response?.data?.detail || "Failed to save"); }
    finally { setSavingSeq(false); }
  };

  const deleteSequence = async (id) => {
    if (!window.confirm("Delete this sequence?")) return;
    try {
      await axios.delete(`${API}/sequences/${id}`);
      setSequences(s => s.filter(seq => seq._id !== id));
      if (selectedSeq?._id === id) { setSelectedSeq(null); setEditingSeq(null); }
      toast.success("Sequence deleted");
    } catch { toast.error("Failed to delete"); }
  };

  const generateWithAI = async () => {
    if (!aiSector || !aiTitle) return toast.error("Select both sector and job title");
    setAiLoading(true);
    try {
      const r = await axios.post(`${API}/sequences/ai-generate`, { sector: aiSector, job_title: aiTitle, num_steps: 3 });
      if (r.data.steps?.length) {
        setEditingSeq(e => ({ ...e, steps: r.data.steps }));
        setAiDialog(false);
        toast.success(`AI generated ${r.data.steps.length} email steps!`);
      }
    } catch (err) { toast.error(err?.response?.data?.detail || "AI generation failed"); }
    finally { setAiLoading(false); }
  };

  const createCampaign = async () => {
    if (!campaignName.trim()) return toast.error("Campaign name required");
    if (!campaignSeqId) return toast.error("Select a sequence");
    if (selectedLeadIds.size === 0) return toast.error("Select at least one lead");
    setCreatingCampaign(true);
    try {
      const r = await axios.post(`${API}/campaigns`, {
        name: campaignName, sequence_id: campaignSeqId, lead_ids: [...selectedLeadIds]
      });
      setCampaigns(c => [r.data, ...c]);
      setCampaignDialog(false);
      setCampaignName(""); setCampaignSeqId(""); setSelectedLeadIds(new Set()); setLeadSearch("");
      toast.success(`Campaign "${r.data.name}" created with ${r.data.leads_count} leads!`);
    } catch (err) { toast.error(err?.response?.data?.detail || "Failed to create campaign"); }
    finally { setCreatingCampaign(false); }
  };

  const sendCampaign = async (campaignId) => {
    setSendingCampaign(campaignId);
    try {
      const r = await axios.post(`${API}/campaigns/${campaignId}/send`);
      toast.success(r.data.message);
      if (r.data.errors?.length) toast.warning(`${r.data.errors.length} emails had errors`);
      loadCampaigns();
    } catch (err) { toast.error(err?.response?.data?.detail || "Send failed"); }
    finally { setSendingCampaign(null); }
  };

  const deleteCampaign = async (id) => {
    if (!window.confirm("Delete this campaign and all its tracking data?")) return;
    try {
      await axios.delete(`${API}/campaigns/${id}`);
      setCampaigns(c => c.filter(x => x._id !== id));
      toast.success("Campaign deleted");
    } catch { toast.error("Failed to delete"); }
  };

  const openTrack = async (campaign) => {
    setTrackDialog(campaign); setLoadingTrack(true);
    const seq = sequences.find(s => s._id === campaign.sequence_id);
    setTrackSeq(seq || null);
    try {
      const r = await axios.get(`${API}/campaigns/${campaign._id}/leads`);
      setTrackLeads(r.data);
    } catch { toast.error("Failed to load tracking"); }
    finally { setLoadingTrack(false); }
  };

  const togglePositive = async (campaignId, trackingId, isPositive) => {
    try {
      const action = isPositive ? "unmark-positive" : "mark-positive";
      await axios.post(`${API}/campaigns/${campaignId}/leads/${trackingId}/${action}`);
      setTrackLeads(ls => ls.map(l => l._id === trackingId ? { ...l, is_positive_response: !isPositive } : l));
      if (trackDialog) {
        setTrackDialog(d => d ? { ...d, positive_count: d.positive_count + (isPositive ? -1 : 1) } : d);
      }
      toast.success(isPositive ? "Response unmarked" : "Marked as positive response!");
    } catch { toast.error("Failed to update status"); }
  };

  const filteredLeads = savedLeads.filter(l =>
    !leadSearch || [`${l.first_name} ${l.last_name}`, l.company, l.email, l.title].join(" ").toLowerCase().includes(leadSearch.toLowerCase())
  );

  return (
    <div className="flex h-screen overflow-hidden fade-in">
      {/* Left sidebar: Sequence list */}
      <div className="w-60 min-w-60 bg-white border-r border-slate-200 flex flex-col">
        <div className="p-4 border-b border-slate-100">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-bold text-slate-900 text-sm">Sequences</h2>
              <p className="text-xs text-slate-400 mt-0.5">{sequences.length} template{sequences.length !== 1 ? "s" : ""}</p>
            </div>
            <Button size="sm" variant="ghost" className="h-7 w-7 p-0 hover:bg-blue-50 hover:text-blue-600" onClick={newSequence} data-testid="new-sequence-btn">
              <Plus className="w-4 h-4" />
            </Button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
          {loadingSeqs ? (
            <div className="p-4 flex justify-center"><Loader2 className="w-4 h-4 animate-spin text-slate-400" /></div>
          ) : sequences.length === 0 ? (
            <div className="p-4 text-center">
              <p className="text-xs text-slate-400 mb-2">No sequences yet</p>
              <Button size="sm" variant="outline" className="text-xs h-7 gap-1" onClick={newSequence}><Plus className="w-3 h-3" />Create one</Button>
            </div>
          ) : sequences.map(seq => (
            <button
              key={seq._id}
              onClick={() => selectSeq(seq)}
              className={`w-full text-left p-2.5 rounded-lg border group transition-colors ${selectedSeq?._id === seq._id ? "bg-blue-50 border-blue-200" : "bg-white border-transparent hover:bg-slate-50 hover:border-slate-200"}`}
              data-testid={`seq-item-${seq._id}`}
            >
              <div className="flex items-start justify-between gap-1">
                <div className="flex-1 min-w-0">
                  <div className={`text-xs font-semibold truncate ${selectedSeq?._id === seq._id ? "text-blue-700" : "text-slate-800"}`}>{seq.name}</div>
                  <div className="text-xs text-slate-400 mt-0.5">{seq.steps?.length || 0} email{(seq.steps?.length || 0) !== 1 ? "s" : ""}</div>
                </div>
                <button onClick={e => { e.stopPropagation(); deleteSequence(seq._id); }} className="opacity-0 group-hover:opacity-100 p-0.5 hover:text-red-500 text-slate-300 flex-shrink-0">
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Main content */}
      <div className="flex-1 overflow-hidden flex flex-col">
        <Tabs defaultValue="sequences" className="flex flex-col flex-1 overflow-hidden">
          <div className="bg-white border-b border-slate-200 px-6 pt-4 flex-shrink-0">
            <div className="flex items-center justify-between mb-3">
              <h1 className="text-xl font-bold text-slate-900">Cold Outreach</h1>
            </div>
            <TabsList className="h-9">
              <TabsTrigger value="sequences" className="text-xs" data-testid="tab-sequences">Sequence Editor</TabsTrigger>
              <TabsTrigger value="campaigns" className="text-xs" data-testid="tab-campaigns">
                Campaigns {campaigns.length > 0 && <span className="ml-1.5 bg-slate-200 text-slate-600 text-xs px-1.5 rounded-full">{campaigns.length}</span>}
              </TabsTrigger>
            </TabsList>
          </div>

          {/* ---- Sequence Editor ---- */}
          <TabsContent value="sequences" className="flex-1 overflow-y-auto p-6 mt-0">
            {!editingSeq ? (
              <div className="flex items-center justify-center h-64">
                <div className="text-center">
                  <Mail className="w-12 h-12 text-slate-200 mx-auto mb-3" />
                  <p className="text-slate-500 font-medium">No sequence selected</p>
                  <p className="text-slate-400 text-sm mt-1 mb-4">Choose a sequence from the left or create a new one</p>
                  <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white gap-1.5" onClick={newSequence}>
                    <Plus className="w-3.5 h-3.5" /> New Sequence
                  </Button>
                </div>
              </div>
            ) : (
              <div className="max-w-2xl space-y-5">
                <div className="flex items-center gap-3">
                  <Input
                    value={editingSeq.name}
                    onChange={e => setEditingSeq(s => ({ ...s, name: e.target.value }))}
                    className="text-lg font-bold border-0 border-b-2 border-slate-200 rounded-none px-0 focus-visible:ring-0 bg-transparent focus:border-blue-400"
                    placeholder="Sequence name..."
                    data-testid="seq-name-input"
                  />
                  <div className="flex gap-2 flex-shrink-0">
                    <Button variant="outline" size="sm" className="gap-1.5 text-xs border-purple-200 text-purple-700 hover:bg-purple-50" onClick={() => setAiDialog(true)} data-testid="ai-generate-btn">
                      <Zap className="w-3.5 h-3.5" /> AI Generate
                    </Button>
                    <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white gap-1.5 text-xs" onClick={saveSequence} disabled={savingSeq} data-testid="save-sequence-btn">
                      {savingSeq ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                      Save
                    </Button>
                  </div>
                </div>

                <p className="text-xs text-slate-400">
                  {editingSeq.steps.length} email step{editingSeq.steps.length !== 1 ? "s" : ""} in sequence
                </p>

                <div className="space-y-4">
                  {editingSeq.steps.map((step, idx) => (
                    <div key={idx} className="bg-white border border-slate-200 rounded-xl p-4 slide-in relative">
                      <div className="flex items-center justify-between mb-3">
                        <div className="flex items-center gap-2">
                          <div className="w-6 h-6 rounded-full bg-blue-100 text-blue-700 text-xs font-bold flex items-center justify-center flex-shrink-0">{step.step_number}</div>
                          <div>
                            <span className="text-xs font-semibold text-slate-700">Email {step.step_number}</span>
                            {idx === 0
                              ? <span className="ml-2 text-xs text-green-600 bg-green-50 px-1.5 py-0.5 rounded-full">Sent immediately</span>
                              : <span className="ml-2 text-xs text-slate-400">After {step.delay_days} day{step.delay_days !== 1 ? "s" : ""}</span>
                            }
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          {idx > 0 && (
                            <div className="flex items-center gap-1.5">
                              <Clock className="w-3.5 h-3.5 text-slate-400" />
                              <Input type="number" min="1" max="30" value={step.delay_days} onChange={e => updateStep(idx, "delay_days", e.target.value)} className="w-14 h-7 text-xs text-center" data-testid={`step-delay-${idx}`} />
                              <span className="text-xs text-slate-400">days</span>
                            </div>
                          )}
                          {editingSeq.steps.length > 1 && (
                            <button onClick={() => removeStep(idx)} className="text-slate-300 hover:text-red-500 transition-colors p-1">
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>
                      <div className="space-y-2">
                        <Input placeholder="Subject line..." value={step.subject} onChange={e => updateStep(idx, "subject", e.target.value)} className="text-sm font-medium" data-testid={`step-subject-${idx}`} />
                        <Textarea placeholder="Email body..." value={step.body} onChange={e => updateStep(idx, "body", e.target.value)} className="text-sm min-h-28 resize-y" data-testid={`step-body-${idx}`} />
                      </div>
                    </div>
                  ))}
                </div>

                <Button variant="outline" size="sm" className="gap-1.5 text-xs" onClick={addStep} data-testid="add-step-btn">
                  <Plus className="w-3.5 h-3.5" /> Add Email Step
                </Button>
              </div>
            )}
          </TabsContent>

          {/* ---- Campaigns ---- */}
          <TabsContent value="campaigns" className="flex-1 overflow-y-auto p-6 mt-0">
            <div className="flex items-center justify-between mb-5">
              <div>
                <h3 className="font-bold text-slate-900">Your Campaigns</h3>
                <p className="text-xs text-slate-400 mt-0.5">Manage bulk email outreach campaigns</p>
              </div>
              <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white gap-1.5 text-xs" onClick={() => { setCampaignDialog(true); loadSavedLeads(); }} data-testid="create-campaign-btn">
                <Plus className="w-3.5 h-3.5" /> New Campaign
              </Button>
            </div>

            {loadingCampaigns ? (
              <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-slate-400" /></div>
            ) : campaigns.length === 0 ? (
              <div className="text-center py-16 bg-white rounded-xl border border-dashed border-slate-300">
                <Send className="w-10 h-10 text-slate-200 mx-auto mb-3" />
                <p className="text-slate-500 font-medium">No campaigns yet</p>
                <p className="text-slate-400 text-sm mt-1 mb-4">Create a campaign to send bulk cold outreach emails</p>
                <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white gap-1.5 text-xs" onClick={() => { setCampaignDialog(true); loadSavedLeads(); }}>
                  <Plus className="w-3.5 h-3.5" /> Create First Campaign
                </Button>
              </div>
            ) : (
              <div className="space-y-3 max-w-3xl">
                {campaigns.map(c => (
                  <div key={c._id} className="bg-white border border-slate-200 rounded-xl p-4 fade-in" data-testid={`campaign-${c._id}`}>
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap mb-2">
                          <h4 className="font-semibold text-slate-900">{c.name}</h4>
                          <CampaignStatusBadge status={c.status} />
                          {c.positive_count > 0 && (
                            <span className="flex items-center gap-1 text-xs text-green-700 bg-green-50 border border-green-200 px-2 py-0.5 rounded-full">
                              <span className="status-dot-green w-1.5 h-1.5" />
                              {c.positive_count} positive {c.positive_count === 1 ? "response" : "responses"}
                            </span>
                          )}
                        </div>
                        <div className="grid grid-cols-3 gap-3">
                          <div className="text-center bg-slate-50 rounded-lg py-2">
                            <div className="text-lg font-bold text-slate-900">{c.leads_count}</div>
                            <div className="text-xs text-slate-500">Leads</div>
                          </div>
                          <div className="text-center bg-slate-50 rounded-lg py-2">
                            <div className="text-lg font-bold text-slate-900">{c.sent_count}</div>
                            <div className="text-xs text-slate-500">Sent</div>
                          </div>
                          <div className="text-center bg-green-50 rounded-lg py-2">
                            <div className="text-lg font-bold text-green-700">{c.positive_count}</div>
                            <div className="text-xs text-green-600">Positive</div>
                          </div>
                        </div>
                        <div className="mt-2 text-xs text-slate-400">
                          Sequence: <span className="text-slate-600 font-medium">{c.sequence_name}</span>
                        </div>
                      </div>
                      <div className="flex flex-col gap-2 flex-shrink-0">
                        <Button size="sm" variant="outline" className="gap-1.5 text-xs w-24" onClick={() => openTrack(c)} data-testid={`track-btn-${c._id}`}>
                          <Eye className="w-3.5 h-3.5" /> Track
                        </Button>
                        <Button
                          size="sm"
                          className="bg-green-600 hover:bg-green-700 text-white gap-1.5 text-xs w-24"
                          onClick={() => sendCampaign(c._id)}
                          disabled={sendingCampaign === c._id}
                          data-testid={`send-btn-${c._id}`}
                        >
                          {sendingCampaign === c._id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                          {sendingCampaign === c._id ? "Sending..." : "Send"}
                        </Button>
                        <button onClick={() => deleteCampaign(c._id)} className="text-slate-300 hover:text-red-500 transition-colors p-1.5 self-center" data-testid={`delete-campaign-${c._id}`}>
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </div>

      {/* ---- AI Generate Dialog ---- */}
      <Dialog open={aiDialog} onOpenChange={setAiDialog}>
        <DialogContent className="sm:max-w-md" data-testid="ai-dialog">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2"><Zap className="w-4 h-4 text-purple-600" />AI Generate Sequence</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <p className="text-sm text-slate-500">Generate a tailored 3-step cold email sequence using Google Gemini AI.</p>
            <div className="space-y-1.5">
              <Label>Target Industry / Sector</Label>
              <Select value={aiSector} onValueChange={setAiSector}>
                <SelectTrigger data-testid="ai-sector-select"><SelectValue placeholder="Select sector..." /></SelectTrigger>
                <SelectContent>{SECTORS.map(s => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label>Target Job Title</Label>
              <Select value={aiTitle} onValueChange={setAiTitle}>
                <SelectTrigger data-testid="ai-title-select"><SelectValue placeholder="Select job title..." /></SelectTrigger>
                <SelectContent>{JOB_TITLES.map(t => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent>
              </Select>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" size="sm" onClick={() => setAiDialog(false)}>Cancel</Button>
            <Button size="sm" className="bg-purple-600 hover:bg-purple-700 text-white gap-1.5" onClick={generateWithAI} disabled={aiLoading} data-testid="ai-generate-confirm">
              {aiLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Zap className="w-3.5 h-3.5" />}
              {aiLoading ? "Generating..." : "Generate"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ---- Create Campaign Dialog ---- */}
      <Dialog open={campaignDialog} onOpenChange={v => { setCampaignDialog(v); if (!v) { setCampaignName(""); setCampaignSeqId(""); setSelectedLeadIds(new Set()); setLeadSearch(""); }}}>
        <DialogContent className="sm:max-w-lg" data-testid="campaign-dialog">
          <DialogHeader>
            <DialogTitle>New Campaign</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-2">
            <div className="space-y-1.5">
              <Label>Campaign Name</Label>
              <Input placeholder="e.g. Q1 Tech CEO Outreach" value={campaignName} onChange={e => setCampaignName(e.target.value)} data-testid="campaign-name-input" />
            </div>
            <div className="space-y-1.5">
              <Label>Email Sequence</Label>
              {sequences.length === 0
                ? <p className="text-xs text-orange-500 flex items-center gap-1"><AlertCircle className="w-3.5 h-3.5" />No sequences. Create one in the Sequence Editor first.</p>
                : <Select value={campaignSeqId} onValueChange={setCampaignSeqId}>
                  <SelectTrigger data-testid="campaign-seq-select"><SelectValue placeholder="Select sequence..." /></SelectTrigger>
                  <SelectContent>{sequences.map(s => <SelectItem key={s._id} value={s._id}>{s.name} ({s.steps?.length || 0} steps)</SelectItem>)}</SelectContent>
                </Select>
              }
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label>Select Leads <span className="text-slate-400 font-normal">({selectedLeadIds.size} selected)</span></Label>
                {savedLeads.length > 0 && (
                  <button className="text-xs text-blue-600 hover:text-blue-700" onClick={() => setSelectedLeadIds(new Set(savedLeads.filter(l => l.email).map(l => l._id)))}>
                    Select all with email
                  </button>
                )}
              </div>
              {savedLeads.length === 0 ? (
                <p className="text-xs text-slate-400 py-2 flex items-center gap-1"><AlertCircle className="w-3.5 h-3.5" />No saved leads. Search and save leads from the Lead Search tab first.</p>
              ) : (
                <>
                  <div className="relative mb-1">
                    <Input placeholder="Filter leads..." value={leadSearch} onChange={e => setLeadSearch(e.target.value)} className="h-8 text-xs" />
                  </div>
                  <div className="max-h-44 overflow-y-auto border border-slate-200 rounded-lg divide-y divide-slate-100">
                    {filteredLeads.map(lead => (
                      <div key={lead._id} className={`flex items-center gap-2.5 px-3 py-2 hover:bg-slate-50 ${!lead.email ? "opacity-60" : ""}`}>
                        <Checkbox
                          checked={selectedLeadIds.has(lead._id)}
                          onCheckedChange={() => { setSelectedLeadIds(prev => { const n = new Set(prev); n.has(lead._id) ? n.delete(lead._id) : n.add(lead._id); return n; }); }}
                          disabled={!lead.email}
                          data-testid={`lead-check-${lead._id}`}
                        />
                        <div className="flex-1 min-w-0">
                          <div className="text-xs font-medium text-slate-800 truncate">{`${lead.first_name} ${lead.last_name}`.trim()}</div>
                          <div className="text-xs text-slate-400 truncate">{lead.title} • {lead.company}</div>
                        </div>
                        {lead.email
                          ? <span className="text-xs text-slate-500 truncate max-w-36 font-mono">{lead.email}</span>
                          : <span className="text-xs text-orange-400">No email</span>
                        }
                      </div>
                    ))}
                    {filteredLeads.length === 0 && <div className="p-4 text-center text-xs text-slate-400">No matching leads</div>}
                  </div>
                </>
              )}
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" size="sm" onClick={() => setCampaignDialog(false)}>Cancel</Button>
            <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white gap-1.5" onClick={createCampaign} disabled={creatingCampaign} data-testid="create-campaign-confirm">
              {creatingCampaign ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
              Create Campaign
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* ---- Track Dialog ---- */}
      <Dialog open={!!trackDialog} onOpenChange={v => { if (!v) setTrackDialog(null); }}>
        <DialogContent className="sm:max-w-3xl max-h-[85vh] overflow-hidden flex flex-col" data-testid="track-dialog">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <TrendingUp className="w-4 h-4 text-green-600" />
              {trackDialog?.name}
            </DialogTitle>
            {trackDialog && (
              <div className="flex gap-4 text-sm text-slate-500 mt-1">
                <span className="flex items-center gap-1"><Users className="w-3.5 h-3.5" />{trackDialog.leads_count} leads</span>
                <span className="flex items-center gap-1"><Mail className="w-3.5 h-3.5" />{trackDialog.sent_count} sent</span>
                {trackDialog.positive_count > 0 && (
                  <span className="flex items-center gap-1 text-green-600"><span className="status-dot-green w-1.5 h-1.5" />{trackDialog.positive_count} positive</span>
                )}
              </div>
            )}
          </DialogHeader>

          <div className="flex-1 overflow-y-auto">
            {loadingTrack ? (
              <div className="flex items-center justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-slate-400" /></div>
            ) : trackLeads.length === 0 ? (
              <p className="text-center text-slate-400 py-8 text-sm">No leads in this campaign</p>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50">
                    <th className="text-left p-3 text-xs font-semibold text-slate-500">Lead</th>
                    <th className="text-left p-3 text-xs font-semibold text-slate-500">Email</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Steps</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Last Sent</th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">
                      <div className="flex items-center justify-center gap-1"><MailOpen className="w-3.5 h-3.5" /> Opens</div>
                    </th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">
                      <div className="flex items-center justify-center gap-1"><MousePointerClick className="w-3.5 h-3.5" /> Clicks</div>
                    </th>
                    <th className="text-center p-3 text-xs font-semibold text-slate-500">Response</th>
                    <th className="p-3 text-xs font-semibold text-slate-500 text-center">Mark</th>
                  </tr>
                </thead>
                <tbody>
                  {trackLeads.map(lead => {
                    const lastSent = lead.sent_steps?.slice(-1)[0]?.sent_at;
                    return (
                      <tr key={lead._id} className={`border-b border-slate-100 hover:bg-slate-50 ${lead.is_positive_response ? "bg-green-50/40" : ""}`} data-testid={`track-lead-${lead._id}`}>
                        <td className="p-3">
                          <div className="font-medium text-slate-800 text-sm">{lead.lead_name || "—"}</div>
                          <div className="text-xs text-slate-400">{[lead.lead_title, lead.lead_company].filter(Boolean).join(" · ")}</div>
                        </td>
                        <td className="p-3 text-xs text-slate-600 font-mono">{lead.lead_email || <span className="text-slate-300">—</span>}</td>
                        <td className="p-3 text-center">
                          <div className="flex items-center justify-center gap-1">
                            {[...Array(Math.max(trackSeq?.steps?.length || 3, lead.current_step || 0))].map((_, i) => (
                              <div key={i} className={`w-2 h-2 rounded-full ${i < (lead.current_step || 0) ? "bg-blue-500" : "bg-slate-200"}`} title={`Step ${i + 1}`} />
                            ))}
                            <span className="text-xs text-slate-500 ml-1">{lead.current_step || 0}/{trackSeq?.steps?.length || "?"}</span>
                          </div>
                        </td>
                        <td className="p-3 text-center text-xs text-slate-500">
                          {lastSent ? new Date(lastSent).toLocaleDateString() : <span className="text-slate-300">—</span>}
                        </td>
                        <td className="p-3 text-center">
                          {lead.open_count > 0 ? (
                            <div className="flex flex-col items-center">
                              <span className="text-sm font-bold text-blue-600">{lead.open_count}</span>
                              {lead.last_opened_at && <span className="text-xs text-slate-400">{new Date(lead.last_opened_at).toLocaleDateString()}</span>}
                            </div>
                          ) : <span className="text-xs text-slate-300">0</span>}
                        </td>
                        <td className="p-3 text-center">
                          {lead.click_count > 0 ? (
                            <div className="flex flex-col items-center">
                              <span className="text-sm font-bold text-purple-600">{lead.click_count}</span>
                              {lead.last_clicked_at && <span className="text-xs text-slate-400">{new Date(lead.last_clicked_at).toLocaleDateString()}</span>}
                            </div>
                          ) : <span className="text-xs text-slate-300">0</span>}
                        </td>
                        <td className="p-3 text-center">
                          {lead.is_positive_response ? (
                            <div className="flex items-center justify-center gap-1.5">
                              <span className="status-dot-green" />
                              <span className="text-xs font-semibold text-green-700">Positive</span>
                            </div>
                          ) : (
                            <div className="flex items-center justify-center gap-1.5">
                              <span className="status-dot-gray" />
                              <span className="text-xs text-slate-400">Pending</span>
                            </div>
                          )}
                        </td>
                        <td className="p-3 text-center">
                          <button
                            onClick={() => togglePositive(trackDialog._id, lead._id, lead.is_positive_response)}
                            className={`p-1.5 rounded-lg transition-colors ${lead.is_positive_response ? "text-green-600 bg-green-100 hover:bg-green-200" : "text-slate-300 hover:text-green-500 hover:bg-green-50"}`}
                            title={lead.is_positive_response ? "Unmark positive" : "Mark as positive response"}
                            data-testid={`toggle-positive-${lead._id}`}
                          >
                            {lead.is_positive_response ? <CheckCircle2 className="w-4 h-4" /> : <Circle className="w-4 h-4" />}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
