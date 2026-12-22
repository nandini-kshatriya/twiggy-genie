import { useEffect, useState } from "react";
import ProfileFields, { type ProfileDraft } from "../components/ProfileFields";
import { Icon } from "../components/ui";
import { api, post } from "../lib/api";
import { allergenLabel, DIET_LABEL } from "../lib/format";
import { useSession } from "../lib/session";
import type { Profile } from "../lib/types";

interface TokenRow {
  id: number;
  label: string;
  prefix: string;
  created_at: string;
  last_used_at: string | null;
}

export default function ProfilePage() {
  const { profile, setProfile, signOut, toast } = useSession();
  const [tab, setTab] = useState<"account" | "assistants">("account");
  const [draft, setDraft] = useState<ProfileDraft>({
    diet: profile.diet,
    allergens: profile.allergens,
    city: profile.city,
    budget: profile.budget,
    address_line: profile.address_line,
  });
  const [saving, setSaving] = useState(false);
  const name = (profile.name || profile.email).replace(/\s*\(.*\)/, "");

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      setProfile(await api<Profile>("/api/me/profile", { method: "PUT", body: JSON.stringify(draft) }));
      toast("Profile saved", "success");
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="container page-pad profile-page">
      <section className="profile-hero">
        <span className="avatar xl">{name.slice(0, 1).toUpperCase()}</span>
        <div className="spacer">
          <h1 className="page-title">{name}</h1>
          <p className="muted small">{profile.email}</p>
          <div className="chips">
            <span className="badge green">{DIET_LABEL[profile.diet]}</span>
            {profile.allergens.map((a) => (
              <span key={a} className="badge red">
                No {allergenLabel(a)}
              </span>
            ))}
            <span className="badge">Budget ₹{profile.budget}</span>
          </div>
        </div>
        <button className="btn ghost sm" onClick={signOut}>
          Sign out
        </button>
      </section>

      <div className="tabs-bar">
        <button className={tab === "account" ? "on" : ""} onClick={() => setTab("account")}>
          Account & preferences
        </button>
        <button className={tab === "assistants" ? "on" : ""} onClick={() => setTab("assistants")}>
          Connect an AI assistant
        </button>
      </div>

      {tab === "account" ? (
        <form className="card pad profile-form" onSubmit={save}>
          <ProfileFields value={draft} onChange={setDraft} />
          <p className="notice info small">
            <Icon name="shield" size={14} /> Your diet and allergies are enforced on every order: on this site, in Genie, from connected assistants
            and in group orders.
          </p>
          <div className="row">
            <span className="spacer" />
            <button className="btn primary" disabled={saving}>
              {saving ? "Saving…" : "Save changes"}
            </button>
          </div>
        </form>
      ) : (
        <Assistants />
      )}
    </div>
  );
}

function Assistants() {
  const { toast } = useSession();
  const [tokens, setTokens] = useState<TokenRow[]>([]);
  const [fresh, setFresh] = useState<string | null>(null);
  const [label, setLabel] = useState("Claude Desktop");
  const mcpUrl = `${window.location.origin}/mcp`;
  const shown = fresh ?? "<your-token>";

  const load = () => api<TokenRow[]>("/api/me/tokens").then(setTokens);
  useEffect(() => {
    load();
  }, []);

  async function create() {
    const res = await post<{ token: string }>("/api/me/tokens", { label });
    setFresh(res.token);
    load();
  }

  async function revoke(id: number) {
    await api(`/api/me/tokens/${id}`, { method: "DELETE" });
    toast("Token revoked", "success");
    load();
  }

  const claudeDesktop = JSON.stringify(
    { mcpServers: { twiggy: { command: "npx", args: ["-y", "mcp-remote", mcpUrl, "--header", `Authorization: Bearer ${shown}`] } } },
    null,
    2,
  );
  const cursor = JSON.stringify({ mcpServers: { twiggy: { url: mcpUrl, headers: { Authorization: `Bearer ${shown}` } } } }, null, 2);

  return (
    <div className="stack">
      <section className="card pad">
        <h3>Personal access tokens</h3>
        <p className="muted small">
          Twiggy's menu, cart and orders are available as MCP tools at <code>{mcpUrl}</code>. Each assistant signs in as you with its own token.
        </p>
        <div className="token-create">
          <input value={label} onChange={(e) => setLabel(e.target.value)} aria-label="Token label" />
          <button className="btn genie" onClick={create}>
            Create token
          </button>
        </div>
        {fresh && (
          <div className="fresh-token">
            <p className="small strong">Copy this token now. It won't be shown again.</p>
            <code>{fresh}</code>
            <button className="btn soft sm" onClick={() => navigator.clipboard?.writeText(fresh).then(() => toast("Token copied", "success"))}>
              Copy
            </button>
          </div>
        )}
        {tokens.length > 0 && (
          <ul className="token-list">
            {tokens.map((t) => (
              <li key={t.id}>
                <span>
                  <strong>{t.label}</strong> <code>{t.prefix}…</code>
                  <small className="muted"> · {t.last_used_at ? `last used ${new Date(t.last_used_at).toLocaleString()}` : "never used"}</small>
                </span>
                <button className="btn ghost sm" onClick={() => revoke(t.id)}>
                  Revoke
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card pad">
        <h3>MCP Inspector</h3>
        <pre>{`npx @modelcontextprotocol/inspector
# Transport: Streamable HTTP
# URL: ${mcpUrl}
# Header: Authorization: Bearer ${shown}`}</pre>
        <h3>Claude Desktop</h3>
        <p className="muted small">Settings → Developer → Edit config, then restart the app.</p>
        <pre>{claudeDesktop}</pre>
        <h3>Cursor</h3>
        <p className="muted small">~/.cursor/mcp.json</p>
        <pre>{cursor}</pre>
      </section>
    </div>
  );
}
