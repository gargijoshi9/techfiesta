import { describe, it, expect } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ReliabilityPage } from '../src/pages/ReliabilityPage';
import { SimulatorPage } from '../src/pages/SimulatorPage';
import { TimedSimulation } from '../src/pages/TimedSimulation';

describe('ReliabilityPage evaluation integration', () => {
  it('renders populated evaluation metrics, calibration notice, and charts when available', () => {
    const html = renderToStaticMarkup(
      <ReliabilityPage
        status={null}
        audit={[]}
        metrics={{
          model_name: 'densenet121-res224-chex',
          checkpoint: 'densenet121-res224-chex',
          device: 'mps',
          loaded: true,
          processed_count: 14,
          available_count: 14,
          avg_inference_latency_ms: 42,
          reference_version: 'v2',
          reference_size: 100,
          reference_threshold: 0.1601,
          distribution_warning_count: 0,
          stability_counts: { Stable: 14 },
          evaluation: {
            dataset_name: 'NIH ChestX-ray14',
            evaluated_configuration: 'Platt-calibrated DenseNet121 (experimental threshold 0.1217)',
            active_live_configuration: 'Uncalibrated DenseNet121 op_norm (threshold 0.50)',
            sample_count: 500,
            exploratory: false,
            calibrated: true,
            calibration_method: 'platt_scaling',
            threshold: 0.1217,
            sensitivity: 0.8404,
            specificity: 0.4384,
            precision: 0.2573,
            f1: 0.394,
            auroc: 0.7288,
            auprc: 0.4347,
            brier_score: 0.1347,
            ece: 0.0279,
            confusion_matrix: { tp: 79, tn: 178, fp: 228, fn: 15 },
            median_latency_ms: 18.7,
            p95_latency_ms: 221.0,
            charts: ['roc_curve.png'],
          },
        }}
      />
    );

    expect(html).toContain('84.0%');
    expect(html).toContain('0.729');
    expect(html).toContain('platt_scaling');
    expect(html).toContain('/api/model/evaluation-chart/roc_curve.png');
    expect(html).toContain('Evaluation charts');
    expect(html).toContain('Model performance');
  });

  it('renders TimedSimulation Queue simulation configuration', () => {
    const html = renderToStaticMarkup(<TimedSimulation cap={2} />);
    expect(html).toContain('Queue simulation');
    expect(html).toContain('Synthetic data');
    expect(html).toContain('Run simulation');
  });

  it('renders SimulatorPage with real dataset replay tab and detailed comparison columns', () => {
    const html = renderToStaticMarkup(
      <SimulatorPage
        cap={2}
        loading={false}
        onChangeCap={() => {}}
        comparison={{
          total_cases: 2,
          bypass_cap: 2,
          flag_threshold: 0.5,
          has_ground_truth: false,
          policies: [
            { policy_name: 'Arrival order (FIFO)', order: ['EX-0001', 'EX-0002'], max_bypasses: 0, protected_count: 0, max_displacement: 0, flagged_mean_rank: 2 },
            { policy_name: 'Model flags first', order: ['EX-0002', 'EX-0001'], max_bypasses: 1, protected_count: 0, max_displacement: 1, flagged_mean_rank: 1 },
            { policy_name: 'VIGIL · cap 2', order: ['EX-0002', 'EX-0001'], max_bypasses: 1, protected_count: 0, max_displacement: 1, flagged_mean_rank: 1 },
          ],
          rows: [
            { case_code: 'EX-0001', arrival_rank: 1, fifo_rank: 1, flags_first_rank: 2, vigil_rank: 2, positions_gained: -1, vigil_bypasses: 1, pneumothorax_score: 0.1, is_flagged: false, is_protected: false, blocked_reason: 'Score below threshold (0.100 < 0.500)' },
            { case_code: 'EX-0002', arrival_rank: 2, fifo_rank: 2, flags_first_rank: 1, vigil_rank: 1, positions_gained: 1, vigil_bypasses: 0, pneumothorax_score: 0.8, is_flagged: true, is_protected: false, blocked_reason: null },
          ],
        }}
      />
    );

    expect(html).toContain('Dataset comparison');
    expect(html).toContain('All examinations (2)');
    expect(html).toContain('Track case');
  });
});
