"""Plot the locked policy contrasts with conditional intervals and roster bounds."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('prior-results', 'prior-bounds', 'secondary-results', 'output'):
        parser.add_argument(f'--{name}', required=True, type=Path)
    args = parser.parse_args()
    primary, bounds = read_json(args.prior_results), read_json(args.prior_bounds)
    secondary = read_json(args.secondary_results)['cohorts']
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'pdf.fonttype': 42})
    fig, axes = plt.subplots(1, 2, figsize=(7.3, 2.9), sharey=True, sharex=True)
    conditional_color, bound_color = '#005A75', '#9EABB2'
    for panel, ax, key, title in zip('ab', axes, ('temporal_holdout', 'geographic_holdout'),
                                    ('2025 temporal holdout', 'Regions 2 and 10 holdout')):
        analysis = primary[key]
        refit = analysis['policies']['hierarchical_logistic']['gain_over_count_per_100']
        model_interval = analysis['interval_primary_gain_per_100']
        count = secondary[key]
        contrasts = [
            (refit, model_interval, bounds[key]['paired_lower_per_100'], bounds[key]['paired_upper_per_100']),
            (count['gain_per_100'], count['interval'], count['full_roster']['lower_per_100'],
             count['full_roster']['upper_per_100']),
        ]
        ax.axvline(0, color='#666666', linewidth=0.9, linestyle='--', zorder=0)
        for y, (estimate, interval, lower, upper) in zip((1, 0), contrasts):
            ax.hlines(y - .14, lower, upper, color=bound_color, linewidth=3)
            ax.scatter([lower, upper], [y - .14] * 2, marker='|', color=bound_color, s=50)
            ax.hlines(y + .12, interval['lower_95'], interval['upper_95'], color=conditional_color, linewidth=2)
            ax.scatter(estimate, y + .12, color=conditional_color, s=30, zorder=3)
        ax.set_title(f'{panel}  {title}', loc='left', fontweight='bold', fontsize=9.5)
        ax.set_xlim(-7, 13)
        ax.set_xticks([-5, 0, 5, 10])
        ax.set_ylim(-.45, 1.45)
        ax.grid(axis='x', linewidth=.5, color='#e1e7e9', zorder=0)
        ax.spines[['top', 'right', 'left']].set_visible(False)
        ax.spines['bottom'].set_color('#a4aeb3')
        ax.tick_params(axis='y', length=0, pad=7)
    axes[0].set_yticks([1, 0], ['Model vs.\nPFAS count', 'PFAS count vs.\nuniform random'])
    fig.text(.58, .22, 'Additional detections per 100 retests', ha='center', fontsize=9)
    fig.legend(handles=[
        Line2D([0], [0], color=conditional_color, marker='o', linewidth=2,
               label='Observed follow-up and 95% interval'),
        Line2D([0], [0], color=bound_color, linewidth=3, label='Full-roster missing-outcome bounds'),
    ], loc='lower center', bbox_to_anchor=(.52, .025), ncol=2, frameon=False, fontsize=8)
    fig.subplots_adjust(left=.17, right=.98, wspace=.12, top=.84, bottom=.34)
    fig.savefig(args.output.with_suffix('.pdf'), bbox_inches='tight')
    fig.savefig(args.output.with_suffix('.png'), bbox_inches='tight', dpi=330)


if __name__ == '__main__':
    main()
