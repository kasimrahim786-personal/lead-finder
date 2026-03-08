import { useState, useCallback, useEffect } from "react";
import axios from "axios";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Checkbox } from "@/components/ui/checkbox";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Search, Download, Save, Linkedin, Mail, Phone, ExternalLink,
  Loader2, ChevronLeft, ChevronRight, Trash2, Database, AlertCircle, Filter, FileSpreadsheet, Upload
} from "lucide-react";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger
} from "@/components/ui/dropdown-menu";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

const COUNTRIES = ["United States", "United Kingdom", "India", "Germany", "Canada", "Australia", "France", "Singapore", "UAE", "Netherlands", "Sweden", "Brazil", "Japan", "South Korea"];
const EMP_RANGES = ["1-10", "11-50", "51-200", "201-500", "501-1000", "1001-5000", "5001+"];
const JOB_TITLES = ["CEO", "CFO", "Founder", "Co-founder", "HR", "Procurement Head", "Travel Head"];
const SECTORS = ["IT / Technology", "Automobiles", "Pharma", "Banking / Finance", "Healthcare", "Manufacturing", "Retail", "Real Estate", "Telecom", "Energy", "Education", "Logistics", "Media", "Food & Beverage"];
const EMP_MAP = { "1-10": "1,10", "11-50": "11,50", "51-200": "51,200", "201-500": "201,500", "501-1000": "501,1000", "1001-5000": "1001,5000", "5001+": "5001,100000" };

// ---- Shared Lead Table Row ----
function LeadRow({ lead, checked, onToggle, onDelete, index }) {
  return (
    <tr className={`border-b border-slate-100 hover:bg-white ${checked ? "bg-blue-50" : index % 2 === 0 ? "bg-white" : "bg-slate-50/40"}`} data-testid={`lead-row-${index}`}>
      <td className="p-3 w-10">
        <Checkbox checked={checked} onCheckedChange={onToggle} />
      </td>
      <td className="p-3 min-w-[160px]">
        <div className="font-medium text-sm text-slate-900">{`${lead.first_name || ""} ${lead.last_name || ""}`.trim() || "—"}</div>
        <div className="text-xs text-slate-500">{lead.title || "—"}</div>
      </td>
      <td className="p-3 min-w-[140px]">
        <div className="text-sm text-slate-700">{lead.company || "—"}</div>
        {lead.country && <div className="text-xs text-slate-400">{lead.country}</div>}
      </td>
      <td className="p-3 min-w-[180px]">
        {lead.email ? (
          <div className="flex items-center gap-1.5">
            <Mail className="w-3 h-3 text-slate-400 flex-shrink-0" />
            <span className="text-xs text-slate-700 font-mono truncate max-w-[160px]">{lead.email}</span>
          </div>
        ) : <span className="text-xs text-slate-300">—</span>}
      </td>
      <td className="p-3 min-w-[130px]">
        {lead.phone ? (
          <div className="flex items-center gap-1.5">
            <Phone className="w-3 h-3 text-slate-400 flex-shrink-0" />
            <span className="text-xs text-slate-700">{lead.phone}</span>
          </div>
        ) : <span className="text-xs text-slate-300">—</span>}
      </td>
      <td className="p-3 w-16 text-center">
        {lead.linkedin_url ? (
          <a href={lead.linkedin_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-700">
            <Linkedin className="w-3.5 h-3.5" />
            <ExternalLink className="w-3 h-3" />
          </a>
        ) : <span className="text-xs text-slate-300">—</span>}
      </td>
      <td className="p-3 w-24">
        <Badge variant="outline" className={`text-xs ${lead.source === "apollo" ? "border-purple-200 text-purple-700 bg-purple-50" : "border-blue-200 text-blue-700 bg-blue-50"}`}>
          {lead.source || "manual"}
        </Badge>
      </td>
      {onDelete && (
        <td className="p-3 w-10">
          <button onClick={() => onDelete(lead._id || lead.id)} className="text-slate-300 hover:text-red-500 transition-colors p-1" data-testid={`delete-lead-${index}`}>
            <Trash2 className="w-3.5 h-3.5" />
          </button>
        </td>
      )}
    </tr>
  );
}

// ---- Table Headers ----
function LeadTableHeader({ allChecked, onToggleAll, showDelete }) {
  return (
    <thead>
      <tr className="bg-white border-b border-slate-200">
        <th className="p-3 w-10">
          <Checkbox checked={allChecked} onCheckedChange={onToggleAll} data-testid="select-all-checkbox" />
        </th>
        {["Name & Title", "Company", "Email", "Phone", "LinkedIn", "Source"].map(h => (
          <th key={h} className="p-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wide">{h}</th>
        ))}
        {showDelete && <th className="p-3 w-10" />}
      </tr>
    </thead>
  );
}

// ---- Export leads array as CSV ----
function exportLeadsAsCSV(leadsArr, filename = "leads.csv") {
  if (!leadsArr.length) { toast.error("No leads to export"); return; }
  const headers = ["First Name", "Last Name", "Title", "Company", "Email", "Phone", "LinkedIn URL", "Country", "Industry", "Source"];
  const rows = leadsArr.map(l => [
    l.first_name || "", l.last_name || "", l.title || "", l.company || "",
    l.email || "", l.phone || "", l.linkedin_url || "",
    l.country || "", l.industry || "", l.source || "",
  ]);
  const csv = [headers, ...rows].map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a"); a.href = url; a.download = filename; a.click();
  URL.revokeObjectURL(url);
  toast.success("Exported!");
}

// ========== SEARCH TAB ==========
function SearchTab({ onSaveSuccess }) {
  const [source, setSource] = useState("apollo");
  const [apolloFilters, setApolloFilters] = useState({ country: "", employee_range: "", job_titles: [], sector: "" });
  const [hunterFilters, setHunterFilters] = useState({ domain: "", company: "", job_title: "" });
  const [leads, setLeads] = useState([]);
  const [selectedIds, setSelectedIds] = useState(new Set());
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const PER_PAGE = 25;

  const toggleTitle = (title) => {
    setApolloFilters(f => ({
      ...f,
      job_titles: f.job_titles.includes(title) ? f.job_titles.filter(t => t !== title) : [...f.job_titles, title]
    }));
  };

  const search = async (p = 1) => {
    setLoading(true); setLeads([]); setSelectedIds(new Set());
    try {
      let res;
      if (source === "apollo") {
        res = await axios.post(`${API}/leads/search/apollo`, {
          country: apolloFilters.country || null,
          employee_range: apolloFilters.employee_range ? EMP_MAP[apolloFilters.employee_range] : null,
          job_titles: apolloFilters.job_titles,
          sector: apolloFilters.sector || null,
          page: p, per_page: PER_PAGE,
        });
      } else {
        res = await axios.post(`${API}/leads/search/hunter`, {
          domain: hunterFilters.domain || null,
          company: hunterFilters.company || null,
          job_title: hunterFilters.job_title || null,
        });
      }
      setLeads(res.data.leads || []);
      setTotal(res.data.total || res.data.leads?.length || 0);
      setPage(p);
      if (!(res.data.leads || []).length) toast.info("No leads found for these criteria");
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Search failed");
    } finally { setLoading(false); }
  };

  const toggleSelect = (id) => setSelectedIds(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const toggleAll = () => selectedIds.size === leads.length ? setSelectedIds(new Set()) : setSelectedIds(new Set(leads.map(l => l.id)));

  const saveSelected = async () => {
    const toSave = leads.filter(l => selectedIds.has(l.id));
    if (!toSave.length) return toast.error("Select at least one lead");
    setSaving(true);
    try {
      await axios.post(`${API}/leads/bulk-save`, toSave.map(l => ({
        first_name: l.first_name || "", last_name: l.last_name || "",
        email: l.email || null, phone: l.phone || null,
        linkedin_url: l.linkedin_url || null, title: l.title || "",
        company: l.company || "", country: l.country || "",
        industry: l.industry || "", source: l.source || source,
      })));
      toast.success(`${toSave.length} leads saved to your database`);
      setSelectedIds(new Set());
      onSaveSuccess?.();
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Failed to save leads");
    } finally { setSaving(false); }
  };

  return (
    <div className="flex h-full overflow-hidden">
      {/* Filters Sidebar */}
      <div className="w-72 min-w-72 bg-white border-r border-slate-200 overflow-y-auto flex flex-col flex-shrink-0">
        <div className="p-4 border-b border-slate-100">
          <div className="flex rounded-lg bg-slate-100 p-1 gap-1">
            {["apollo", "hunter"].map(s => (
              <button key={s} onClick={() => { setSource(s); setLeads([]); setSelectedIds(new Set()); }}
                className={`flex-1 py-1.5 px-3 rounded-md text-xs font-semibold transition-colors ${source === s ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-700"}`}
                data-testid={`source-${s}`}>
                {s === "apollo" ? "Apollo.io" : "Hunter.io"}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 p-4 space-y-4 overflow-y-auto">
          {source === "apollo" ? (
            <>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-slate-700">Country</Label>
                <Select value={apolloFilters.country} onValueChange={v => setApolloFilters(f => ({ ...f, country: v }))}>
                  <SelectTrigger className="h-9 text-sm" data-testid="filter-country">
                    <SelectValue placeholder="All countries" />
                  </SelectTrigger>
                  <SelectContent>{COUNTRIES.map(c => <SelectItem key={c} value={c}>{c}</SelectItem>)}</SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-slate-700">Company Size</Label>
                <Select value={apolloFilters.employee_range} onValueChange={v => setApolloFilters(f => ({ ...f, employee_range: v }))}>
                  <SelectTrigger className="h-9 text-sm" data-testid="filter-employees">
                    <SelectValue placeholder="Any size" />
                  </SelectTrigger>
                  <SelectContent>{EMP_RANGES.map(r => <SelectItem key={r} value={r}>{r} employees</SelectItem>)}</SelectContent>
                </Select>
              </div>
              <div className="space-y-2">
                <Label className="text-xs font-semibold text-slate-700">Job Title / Role</Label>
                <div className="space-y-2">
                  {JOB_TITLES.map(title => (
                    <div key={title} className="flex items-center gap-2">
                      <Checkbox id={`title-${title}`} checked={apolloFilters.job_titles.includes(title)} onCheckedChange={() => toggleTitle(title)} data-testid={`title-${title.toLowerCase().replace(/\s+/g, '-')}`} />
                      <label htmlFor={`title-${title}`} className="text-sm text-slate-700 cursor-pointer select-none">{title}</label>
                    </div>
                  ))}
                </div>
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-slate-700">Industry / Sector</Label>
                <Select value={apolloFilters.sector} onValueChange={v => setApolloFilters(f => ({ ...f, sector: v }))}>
                  <SelectTrigger className="h-9 text-sm" data-testid="filter-sector">
                    <SelectValue placeholder="All sectors" />
                  </SelectTrigger>
                  <SelectContent>{SECTORS.map(s => <SelectItem key={s} value={s}>{s}</SelectItem>)}</SelectContent>
                </Select>
              </div>
            </>
          ) : (
            <>
              <div className="bg-blue-50 border border-blue-100 rounded-lg p-3 text-xs text-blue-700">
                Hunter.io finds all professional emails for a company domain.
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-slate-700">Company Domain</Label>
                <Input placeholder="e.g. stripe.com" value={hunterFilters.domain} onChange={e => setHunterFilters(f => ({ ...f, domain: e.target.value }))} className="h-9 text-sm" data-testid="hunter-domain-input" />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-slate-700">Company Name</Label>
                <Input placeholder="e.g. Stripe" value={hunterFilters.company} onChange={e => setHunterFilters(f => ({ ...f, company: e.target.value }))} className="h-9 text-sm" data-testid="hunter-company-input" />
              </div>
              <div className="space-y-1.5">
                <Label className="text-xs font-semibold text-slate-700">Job Title Filter</Label>
                <Input placeholder="e.g. CEO" value={hunterFilters.job_title} onChange={e => setHunterFilters(f => ({ ...f, job_title: e.target.value }))} className="h-9 text-sm" data-testid="hunter-title-input" />
              </div>
            </>
          )}
        </div>

        <div className="p-4 border-t border-slate-100 space-y-2">
          <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white" onClick={() => search(1)} disabled={loading} data-testid="search-btn">
            {loading ? <Loader2 className="w-4 h-4 animate-spin mr-2" /> : <Search className="w-4 h-4 mr-2" />}
            {loading ? "Searching..." : "Search Leads"}
          </Button>
          <button className="w-full text-xs text-slate-400 hover:text-slate-600 py-1"
            onClick={() => { setApolloFilters({ country: "", employee_range: "", job_titles: [], sector: "" }); setHunterFilters({ domain: "", company: "", job_title: "" }); }}>
            Clear filters
          </button>
        </div>
      </div>

      {/* Results */}
      <div className="flex-1 overflow-auto bg-slate-50 flex flex-col">
        <div className="sticky top-0 z-10 bg-white border-b border-slate-200 px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-sm font-semibold text-slate-900">
              {loading ? "Searching..." : leads.length > 0 ? `${total.toLocaleString()} results` : "Search for leads"}
            </span>
            {selectedIds.size > 0 && <Badge variant="secondary" className="bg-blue-50 text-blue-700">{selectedIds.size} selected</Badge>}
          </div>
          <div className="flex gap-2">
            {leads.length > 0 && (
              <>
                <Button variant="outline" size="sm" className="gap-1.5 text-xs" onClick={() => exportLeadsAsCSV(selectedIds.size > 0 ? leads.filter(l => selectedIds.has(l.id)) : leads)} data-testid="export-csv-btn">
                  <Download className="w-3.5 h-3.5" /> Export CSV
                </Button>
                <Button size="sm" className="bg-blue-600 hover:bg-blue-700 text-white gap-1.5 text-xs" onClick={saveSelected} disabled={saving || selectedIds.size === 0} data-testid="save-leads-btn">
                  {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                  Save {selectedIds.size > 0 ? `${selectedIds.size} Selected` : ""}
                </Button>
              </>
            )}
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center h-64"><div className="text-center"><Loader2 className="w-8 h-8 animate-spin text-blue-600 mx-auto mb-3" /><p className="text-slate-500 text-sm">Searching {source === "apollo" ? "Apollo.io" : "Hunter.io"}...</p></div></div>
        ) : leads.length === 0 ? (
          <div className="flex items-center justify-center h-64"><div className="text-center"><Search className="w-12 h-12 text-slate-200 mx-auto mb-3" /><p className="text-slate-500 font-medium">No results yet</p><p className="text-slate-400 text-sm mt-1">Set your filters and click Search</p></div></div>
        ) : (
          <div className="overflow-x-auto flex-1">
            <table className="w-full" data-testid="leads-table">
              <LeadTableHeader allChecked={selectedIds.size === leads.length} onToggleAll={toggleAll} showDelete={false} />
              <tbody>
                {leads.map((lead, i) => (
                  <LeadRow key={lead.id} lead={lead} checked={selectedIds.has(lead.id)} onToggle={() => toggleSelect(lead.id)} index={i} />
                ))}
              </tbody>
            </table>
            {source === "apollo" && total > PER_PAGE && (
              <div className="flex items-center justify-between px-4 py-3 bg-white border-t border-slate-200">
                <span className="text-xs text-slate-500">Page {page} of {Math.ceil(total / PER_PAGE)}</span>
                <div className="flex gap-2">
                  <Button variant="outline" size="sm" disabled={page === 1} onClick={() => search(page - 1)} className="gap-1"><ChevronLeft className="w-3.5 h-3.5" /> Prev</Button>
                  <Button variant="outline" size="sm" disabled={page >= Math.ceil(total / PER_PAGE)} onClick={() => search(page + 1)} className="gap-1">Next <ChevronRight className="w-3.5 h-3.5" /></Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

// ========== SAVED LEADS TAB ==========
function SavedLeadsTab({ refreshKey }) {
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState(new Set());
  const [deleting, setDeleting] = useState(null);
  const [importing, setImporting] = useState(false);
  const [search, setSearch] = useState("");

  useEffect(() => {
    loadLeads();
  }, [refreshKey]);

  const loadLeads = async () => {
    setLoading(true);
    try {
      const r = await axios.get(`${API}/leads`);
      setLeads(r.data);
    } catch { toast.error("Failed to load saved leads"); }
    finally { setLoading(false); }
  };

  const deleteLead = async (id) => {
    if (!id) return;
    setDeleting(id);
    try {
      await axios.delete(`${API}/leads/${id}`);
      setLeads(ls => ls.filter(l => l._id !== id));
      setSelectedIds(prev => { const n = new Set(prev); n.delete(id); return n; });
      toast.success("Lead deleted");
    } catch { toast.error("Failed to delete"); }
    finally { setDeleting(null); }
  };

  const bulkDelete = async () => {
    if (!selectedIds.size) return;
    if (!window.confirm(`Delete ${selectedIds.size} leads?`)) return;
    for (const id of selectedIds) await deleteLead(id);
    setSelectedIds(new Set());
  };

  const toggleSelect = (id) => setSelectedIds(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const filtered = leads.filter(l =>
    !search || [`${l.first_name} ${l.last_name}`, l.company, l.email, l.title].join(" ").toLowerCase().includes(search.toLowerCase())
  );

  const exportServerCSV = async () => {
    try {
      const r = await axios.get(`${API}/leads/export/csv`, { responseType: "blob" });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement("a"); a.href = url; a.download = "saved_leads.csv"; a.click();
      URL.revokeObjectURL(url);
      toast.success("Leads exported!");
    } catch { toast.error("Export failed"); }
  };

  const downloadTemplate = async (format = "csv") => {
    try {
      const endpoint = format === "xlsx" ? `${API}/leads/xlsx-template` : `${API}/leads/csv-template`;
      const r = await axios.get(endpoint, { responseType: "blob" });
      const url = URL.createObjectURL(r.data);
      const a = document.createElement("a"); a.href = url; a.download = `leads_template.${format}`; a.click();
      URL.revokeObjectURL(url);
    } catch { toast.error("Failed to download template"); }
  };

  const triggerImport = (format = "csv") => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = format === "xlsx" ? ".xlsx,.xls" : ".csv";
    input.onchange = async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      setImporting(true);
      try {
        const fd = new FormData();
        fd.append("file", file);
        const endpoint = format === "xlsx" ? `${API}/leads/import/xlsx` : `${API}/leads/import/csv`;
        const r = await axios.post(endpoint, fd, { headers: { "Content-Type": "multipart/form-data" } });
        toast.success(r.data.message);
        loadLeads();
      } catch (err) {
        toast.error(err?.response?.data?.detail || "Import failed");
      } finally { setImporting(false); }
    };
    input.click();
  };

  return (
    <div className="flex flex-col h-full overflow-hidden">
      {/* Toolbar */}
      <div className="bg-white border-b border-slate-200 px-6 py-3 flex items-center justify-between flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <Input
              placeholder="Filter leads..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="h-8 pl-8 text-xs w-56"
              data-testid="saved-leads-search"
            />
          </div>
          <span className="text-sm text-slate-500">
            {filtered.length} / {leads.length} leads
          </span>
          {selectedIds.size > 0 && <Badge className="bg-blue-50 text-blue-700 border-blue-200">{selectedIds.size} selected</Badge>}
        </div>
        <div className="flex gap-2">
          {selectedIds.size > 0 && (
            <Button variant="outline" size="sm" className="gap-1.5 text-xs text-red-600 border-red-200 hover:bg-red-50" onClick={bulkDelete} data-testid="bulk-delete-btn">
              <Trash2 className="w-3.5 h-3.5" /> Delete Selected
            </Button>
          )}
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm" className="gap-1.5 text-xs text-slate-600 hover:bg-slate-100" data-testid="download-template-btn">
                <Download className="w-3.5 h-3.5" /> Template
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => downloadTemplate("csv")} data-testid="download-csv-template">
                <Download className="w-3.5 h-3.5 mr-2" /> CSV Template
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => downloadTemplate("xlsx")} data-testid="download-xlsx-template">
                <FileSpreadsheet className="w-3.5 h-3.5 mr-2" /> Excel Template
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline" size="sm" className="gap-1.5 text-xs bg-blue-50 text-blue-700 border-blue-200 hover:bg-blue-100" disabled={importing} data-testid="import-btn">
                {importing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
                {importing ? "Importing..." : "Import"}
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => triggerImport("csv")} data-testid="import-csv-btn">
                <Save className="w-3.5 h-3.5 mr-2" /> Import CSV
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => triggerImport("xlsx")} data-testid="import-xlsx-btn">
                <FileSpreadsheet className="w-3.5 h-3.5 mr-2" /> Import Excel (XLSX)
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          {filtered.length > 0 && (
            <>
              <Button variant="outline" size="sm" className="gap-1.5 text-xs" onClick={() => exportLeadsAsCSV(filtered)} data-testid="export-filtered-btn">
                <Download className="w-3.5 h-3.5" /> Export Filtered
              </Button>
              <Button variant="outline" size="sm" className="gap-1.5 text-xs bg-green-50 text-green-700 border-green-200 hover:bg-green-100" onClick={exportServerCSV} data-testid="export-all-btn">
                <Download className="w-3.5 h-3.5" /> Export All CSV
              </Button>
            </>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="flex-1 overflow-auto bg-slate-50">
        {loading ? (
          <div className="flex items-center justify-center h-32"><Loader2 className="w-6 h-6 animate-spin text-slate-400" /></div>
        ) : leads.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-center">
            <Database className="w-12 h-12 text-slate-200 mx-auto mb-3" />
            <p className="text-slate-500 font-medium">No saved leads yet</p>
            <p className="text-slate-400 text-sm mt-1">Search and save leads from the Search tab</p>
          </div>
        ) : (
          <table className="w-full" data-testid="saved-leads-table">
            <LeadTableHeader allChecked={filtered.length > 0 && selectedIds.size === filtered.length} onToggleAll={() => selectedIds.size === filtered.length ? setSelectedIds(new Set()) : setSelectedIds(new Set(filtered.map(l => l._id)))} showDelete={true} />
            <tbody>
              {filtered.map((lead, i) => (
                <LeadRow
                  key={lead._id}
                  lead={lead}
                  checked={selectedIds.has(lead._id)}
                  onToggle={() => toggleSelect(lead._id)}
                  onDelete={deleteLead}
                  index={i}
                />
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

// ========== MAIN PAGE ==========
export default function LeadSearch() {
  const [activeTab, setActiveTab] = useState("search");
  const [savedRefreshKey, setSavedRefreshKey] = useState(0);

  return (
    <div className="flex flex-col h-screen overflow-hidden fade-in">
      <div className="bg-white border-b border-slate-200 px-6 pt-4 flex-shrink-0">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Lead Search</h1>
            <p className="text-xs text-slate-500">Find and manage B2B contacts</p>
          </div>
        </div>
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList className="h-9">
            <TabsTrigger value="search" className="text-xs gap-1.5" data-testid="tab-search">
              <Search className="w-3.5 h-3.5" /> Search
            </TabsTrigger>
            <TabsTrigger value="saved" className="text-xs gap-1.5" data-testid="tab-saved">
              <Database className="w-3.5 h-3.5" /> Saved Leads
            </TabsTrigger>
          </TabsList>

          <TabsContent value="search" className="mt-0 h-[calc(100vh-105px)]">
            <SearchTab onSaveSuccess={() => setSavedRefreshKey(k => k + 1)} />
          </TabsContent>
          <TabsContent value="saved" className="mt-0 h-[calc(100vh-105px)]">
            <SavedLeadsTab refreshKey={savedRefreshKey} />
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}
