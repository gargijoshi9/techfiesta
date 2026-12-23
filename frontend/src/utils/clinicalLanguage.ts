import type { Examination } from '../types/vigil';

export const findingDescriptions: Record<string,string> = {
  Pneumothorax:'Air in the space around the lung.',
  'Pleural Effusion':'Fluid in the space around the lung.',
  Edema:'Fluid buildup within the lung tissue.',
  'Lung Opacity':'An area that appears denser than usual on the X-ray.',
  Cardiomegaly:'An enlarged heart silhouette.',
  Consolidation:'An area of lung that may contain fluid or other material instead of air.',
  Abnormality:'An unspecified possible abnormality; this score does not identify a particular diagnosis.',
};
export const formatScore = (v: number | null | undefined) => typeof v==='number' && Number.isFinite(v) ? v.toFixed(3) : 'Not available';
export function decisionText(s:string) {
  if (/bypass protection/i.test(s)) return 'Waiting case protected — other routine AI-prioritized cases cannot pass it again.';
  if (/waiting.time protection/i.test(s)) return 'Waiting case protected — the configured waiting threshold has been reached.';
  if (/eligible model flag/i.test(s)) return 'AI flagged this scan for earlier review; reliability checks allowed promotion.';
  if (/clinician emergency/i.test(s)) return 'Emergency priority assigned by a clinician.';
  if (/clinician urgent/i.test(s)) return 'Urgent priority assigned by a clinician.';
  if (/reliability concern|manual review requested/i.test(s)) return 'AI checks need human attention; review in person.';
  if (/earliest arrival|fifo/i.test(s)) return 'Earliest arrival in the queue.';
  return s;
}
export function advisoryText(s:string) {
  if (/insufficient.models/i.test(s)) return s.split(':')[0]+': not enough model results to compare.';
  if (/disagreement/i.test(s)) return s.split(':')[0]+': AI models returned differing results.';
  if (/unfamiliarity|distribution/i.test(s)) return 'Image familiarity check needs attention; compare the original image.';
  if (/TTA|unstable|stability/i.test(s)) return 'The AI result changes or is unavailable when image settings vary slightly.';
  if (/not clinically validated/i.test(s)) return 'Body region unconfirmed or regional AI not clinically validated. Review the original scan.';
  if (/manual review/i.test(s)) return s;
  return s;
}
export function shiftText(s?: string|null) {
  return s==='Within reference'?'Similar to reference images':s==='Unfamiliarity warning'?'Unfamiliar image':s==='Not applicable'?'Not applicable':'Reference check unavailable';
}
export function stabilityText(s?: string|null) {
  return s==='Stable'?'Consistent':s==='Moderate variability'?'Some variation':s==='Unstable'?'Inconsistent':'Not assessed';
}
export function sourceText(s:string) {
  return s==='operator'?'Confirmed by operator':s==='sample_manifest'?'From sample record':s==='legacy_unconfirmed'?'Not yet confirmed':'Not assigned';
}
export function caseAssessment(ex: Examination) {
  if(ex.review_status==='reviewed') return {label:'Reviewed',tone:'teal'};
  if(ex.needs_manual_review || ex.prediction?.status!=='available') return {label:'Needs attention',tone:'amber'};
  if(ex.is_flagged) return {label:'AI flagged',tone:'blue'};
  return {label:'Awaiting review',tone:'neutral'};
}
export function modelLabel(s:string) {
  if(s.includes('densenet')) return 'Primary chest model';
  if(s.includes('resnet50')) return 'Second chest model';
  if(s.includes('efficientnet')) return 'Additional chest model';
  return s;
}
export const humanEvent=(s:string)=>s.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase());
