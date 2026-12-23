import { useState } from 'react';
import { BODY_PARTS, regionLabel, type BodyPart, type Examination } from '../types/vigil';
import { sourceText } from '../utils/clinicalLanguage';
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
        : 'Body-part suggestion unavailable. Select and confirm manually.');
    } catch (e) { setSuggestion(e instanceof Error ? e.message : 'Suggestion failed.'); }
    finally { setLoading(false); }
  };
  return <section className="space-y-3 rounded-lg border border-[#dce5e9] bg-[#f7fafb] p-4 text-sm">
    <h2 className="text-base font-semibold">Body part</h2>
    <p>{regionLabel(exam.body_part)} · {sourceText(exam.region_source)}</p>
    {exam.region_source === 'legacy_unconfirmed' && <p className="text-[#855112]">Earlier chest AI results are hidden until the body part is confirmed. Completed reviews cannot be changed.</p>}
    {exam.body_part !== 'chest' && <p className="text-[#536975]">Regional scores are research-only and do not set urgency. Manual review required.</p>}
    {exam.review_status === 'pending' && <>
      <button type="button" disabled={disabled || loading} onClick={() => void suggest()} className="clinic-btn">{loading ? 'Checking…' : 'Suggest body part'}</button>
      {suggestion && <p role="status" className="text-[#536975]">{suggestion} — suggestion only; confirm manually.</p>}
      <label className="block">Confirm body part
        <select value={part} disabled={disabled} onChange={e => setPart(e.target.value as BodyPart)} className="mt-1 block w-full clinic-field">
          {BODY_PARTS.map(p => <option key={p} value={p}>{regionLabel(p)}{p === 'chest' ? ' (frontal)' : ''}</option>)}
        </select>
      </label>
      <label className="block">Reason
        <input value={reason} disabled={disabled} maxLength={500} onChange={e => setReason(e.target.value)} placeholder="Region confirmed or corrected" className="mt-1 block w-full clinic-field" />
      </label>
      <button type="button" disabled={disabled || loading || !reason.trim()} onClick={() => void onUpdate(exam.id, part, exam.region_version, reason)} className="clinic-btn clinic-btn-primary">Confirm and recheck scan</button>
    </>}
  </section>;
}
