import { useState } from 'react';
import { BODY_PARTS, regionLabel, type BodyPart, type Examination } from '../types/vigil';
import { api } from '../services/api';

export function AnatomyPanel({exam, disabled, onUpdate}: {
  exam: Examination; disabled: boolean;
  onUpdate: (id: number, part: BodyPart, version: number, reason: string) => Promise<void>;
}) {
  const [part, setPart] = useState<BodyPart>(exam.body_part);
  const [reason, setReason] = useState('');
  const [suggestion, setSuggestion] = useState('');
  const [loading, setLoading] = useState(false);
  const suggest = async () => {
    setLoading(true);
    try {
      const res = await api.suggestAnatomy(exam.id);
      setSuggestion(res.status === 'available'
        ? Object.entries(res.scores).sort((a,b) => b[1]-a[1]).slice(0,3).map(([p,s]) => p + ' ' + s.toFixed(3)).join(' · ')
        : res.message ?? 'Anatomy model unavailable.');
    } catch (e) { setSuggestion(e instanceof Error ? e.message : 'Suggestion failed.'); }
    finally { setLoading(false); }
  };
  return <section className="space-y-3 rounded-xl border border-[#244b58] bg-[#153642] p-4 text-sm">
    <h2 className="text-base font-semibold">Anatomical region</h2>
    <p>{regionLabel(exam.body_part)} · {exam.region_source.replaceAll('_', ' ')}</p>
    {exam.region_source === 'legacy_unconfirmed' && <p className="text-[#FFCD90]">Legacy chest result withheld until the region is confirmed. Reviewed records cannot be changed.</p>}
    {exam.body_part !== 'chest' && <p className="text-[#c5dade]">Regional scores are research-only and do not set urgency. Manual review required.</p>}
    {exam.review_status === 'pending' && <>
      <button type="button" disabled={disabled || loading} onClick={() => void suggest()} className="rounded-lg border border-[#73DFCA] px-3 py-2 disabled:opacity-50">{loading ? 'Checking…' : 'Suggest anatomy'}</button>
      {suggestion && <p role="status" className="text-[#c5dade]">{suggestion} — suggestion only; confirm manually.</p>}
      <label className="block">Confirm region
        <select value={part} disabled={disabled} onChange={e => setPart(e.target.value as BodyPart)} className="mt-1 block w-full rounded bg-white p-2 text-[#102C36]">
          {BODY_PARTS.map(p => <option key={p} value={p}>{regionLabel(p)}{p === 'chest' ? ' (frontal)' : ''}</option>)}
        </select>
      </label>
      <label className="block">Reason
        <input value={reason} disabled={disabled} maxLength={500} onChange={e => setReason(e.target.value)} placeholder="Region confirmed or corrected" className="mt-1 block w-full rounded bg-white p-2 text-[#102C36]" />
      </label>
      <button type="button" disabled={disabled || loading || !reason.trim()} onClick={() => void onUpdate(exam.id, part, exam.region_version, reason)} className="rounded-lg bg-[#73DFCA] px-3 py-2 text-[#102C36] disabled:opacity-50">Confirm &amp; re-analyze</button>
    </>}
  </section>;
}
