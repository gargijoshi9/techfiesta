import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import assert from 'node:assert/strict';
import {WorklistPage} from '../src/pages/WorklistPage';
import {StudioPage} from '../src/pages/StudioPage';
import {SimulatorPage} from '../src/pages/SimulatorPage';
import {ReliabilityPage} from '../src/pages/ReliabilityPage';
import {caseAssessment,formatScore,shiftText} from '../src/utils/clinicalLanguage';
import type {Examination,ModelMetrics,QueueComparison} from '../src/types/vigil';
const noop=()=>{},asyncNoop=async()=>{};
const exam:Examination={
 id:1,case_code:'UI-TEST',image_hash:'test',original_filename:'test-only.png',image_format:'PNG',width:256,height:256,contrast_std:22,
 quality_warnings:[],source_type:'sample',body_part:'chest',region_source:'sample_manifest',region_version:0,dataset_name:'UI test only',ground_truth_label:null,
 upload_timestamp:'2026-12-23T10:00:00Z',review_status:'pending',reviewed_at:null,bypass_count:1,manual_priority:true,priority_level:'emergency',priority_reason:null,priority_updated_at:null,emergency_acknowledged_at:null,priority_version:1,review_advisories:['Edema: disagreement'],needs_manual_review:true,wait_seconds:100,is_protected:false,is_flagged:false,image_url:'/api/cases/1/image',
 prediction:{model_name:'test',model_version:'test',device:'cpu',status:'available',error_message:null,target_finding:'Pneumothorax',pneumothorax_score:.3,pathology_scores:{Pneumothorax:.3,Edema:.2},calibrated:false,inference_latency_ms:10,heatmap_status:'unavailable',heatmap_url:null,tta_mean_score:.3,tta_std_score:.01,tta_passes:5,stability_label:'Stable',shift_status:'Within reference',shift_distance:.1,shift_reference_size:100,shift_threshold:.16,model_evidence:null}
};
const actions={onSetPriority:asyncNoop,onAcknowledge:asyncNoop};
const work={stats:null,queue:null,cases:[exam],reviews:[],selectedId:1,filterStatus:'all' as const,search:'',currentPage:1,loading:false,busyAction:null,error:null,onFilterChange:noop,onSearchChange:noop,onPageChange:noop,onSelect:noop,onOpenStudio:noop,onUploadSingle:noop,onUploadBatch:noop,onImportSamples:noop,onReviewSuggested:noop,onOverrideReview:noop,onRefresh:noop,onClearAll:noop,...actions};
const studio={cases:[exam],selectedId:1,busyAction:null,onSelect:noop,onBackToWorklist:noop,onReview:noop,onDelete:noop,onUpdateRegion:asyncNoop,...actions};
const render=(x:React.ReactElement)=>renderToStaticMarkup(x);
let html=render(<WorklistPage {...work}/>);assert(html.includes('UI-TEST'));assert(html.includes('Acknowledge emergency'));assert(html.includes('Needs attention'));assert(html.includes('0.300'));
html=render(<WorklistPage {...work} cases={[]}/>);assert(html.includes('No examinations yet'));
html=render(<StudioPage {...studio}/>);assert(html.includes('Air in the space around the lung'));assert(html.includes('Uncalibrated scores'));assert(html.includes('Overlay unavailable'));assert(html.includes('Complete review'));
html=render(<StudioPage {...studio} cases={[{...exam,body_part:'wrist',prediction:null}]}/>);assert(html.includes('AI findings unavailable'));assert(!html.includes('Air in the space around the lung'));
html=render(<ReliabilityPage status={null} metrics={null} audit={[]}/>);assert(html.includes('Evaluation results are not available yet'));assert(!html.includes('NaN'));
const metrics:ModelMetrics={model_name:'test-only',checkpoint:'test',device:'cpu',loaded:true,processed_count:10,available_count:10,avg_inference_latency_ms:null,reference_size:0,distribution_warning_count:0,stability_counts:{Stable:2},evaluation:{sample_count:10,exploratory:true,threshold:.5,sensitivity:.6,specificity:.8,f1:.65,auroc:.75,confusion_matrix:{tp:3,tn:4,fp:1,fn:2},median_latency_ms:null}};
html=render(<ReliabilityPage status={null} metrics={metrics} audit={[]}/>);assert(html.includes('60.0%'));assert(html.includes('Detection rate (sensitivity)'));assert(html.includes('3 detected'));assert(html.includes('2 missed'));
const comparison:QueueComparison={total_cases:1,bypass_cap:2,flag_threshold:.5,has_ground_truth:false,policies:['FIFO','AI','VIGIL'].map(policy_name=>({policy_name,order:['UI-TEST'],max_bypasses:0,protected_count:0,max_displacement:0,flagged_mean_rank:null})),rows:[{case_code:'UI-TEST',arrival_rank:1,fifo_rank:1,flags_first_rank:1,vigil_rank:1,vigil_bypasses:0,pneumothorax_score:.3,is_flagged:false,is_protected:false}]};
html=render(<SimulatorPage comparison={comparison} cap={2} loading={false} onChangeCap={noop}/>);assert(html.includes('All three policies currently give the same review order'));assert(html.includes('Synthetic')||html.includes('generated research cases'));
html=render(<SimulatorPage comparison={comparison} cap={3} loading={true} onChangeCap={noop}/>);assert(html.includes('Previously calculated results are hidden'));assert(!html.includes('UI-TEST'));
assert.equal(caseAssessment({...exam,review_status:'reviewed'}).label,'Reviewed');assert.equal(formatScore(null),'Not available');assert.equal(shiftText('Reference data insufficient'),'Reference check unavailable');
console.log('Clinical UI: 10 render and wording checks passed (test fixtures only)');
