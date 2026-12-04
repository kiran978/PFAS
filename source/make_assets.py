"""Create the JHM submission figures and editable tables from frozen outputs."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BLUE, TEAL, GOLD, GRAY, INK = '#24577B', '#007369', '#A7521B', '#75858F', '#183446'
COHORTS = ('temporal_holdout', 'geographic_holdout')
TITLES = ('2025 temporal holdout', 'Regions 2 and 10')


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as fp:
        return list(csv.DictReader(fp))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(fig, path):
    fig.savefig(path.with_suffix('.pdf'), facecolor='white', bbox_inches='tight', pad_inches=.12)
    fig.savefig(path.with_suffix('.png'), dpi=330, facecolor='white', bbox_inches='tight', pad_inches=.12)
    plt.close(fig)


def panel(ax, x, y, w, h, title, label, color, heading=10, body=8.3):
    patch = FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.010,rounding_size=0.025',
                           edgecolor=color,facecolor='white', linewidth=1.2)
    ax.add_patch(patch)
    ax.text(x+w/2,y+h*.66,title,ha='center',va='center',color=color,fontsize=heading,weight='bold')
    ax.text(x+w/2,y+h*.29,label,ha='center',va='center',color=INK,fontsize=body,linespacing=1.3)


def flow(out, source, primary):
    fig, ax=plt.subplots(figsize=(7.55,4.3),layout='constrained')
    ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
    eligible = sum(d.get('eligible',0) for d in source['baseline_by_source'].values())
    screened = source['ingestion_audit']['distinct_entry_points']
    panel(ax,.23,.79,.54,.15,f'{screened:,} federal entry points screened','UCMR 5 · any PFAS record',BLUE)
    ax.annotate('',xy=(.5,.70),xytext=(.5,.79),arrowprops={'arrowstyle':'->','color':GRAY})
    panel(ax,.23,.54,.54,.15,f'{eligible:,} first visits eligible','Same-day 29-analyte panel · both targets <4 ng/L',TEAL)
    ax.text(.81,.745,f'{screened-eligible:,} eligibility exclusions',color=GRAY,ha='center',fontsize=8.3)
    centers=[.17,.5,.83]
    ax.plot([.17,.83],[.465,.465],color=GRAY,lw=.9)
    ax.plot([.5,.5],[.465,.54],color=GRAY,lw=.9)
    for x in centers:
        ax.annotate('', xy=(x,.386),xytext=(x,.465),arrowprops={'arrowstyle':'->','color':GRAY})
    temporal, geographic=(primary[key] for key in COHORTS)
    specs=[('Development','10,231 assigned\n9,193 evaluable',BLUE),
           ('2025 temporal holdout',f"{temporal['actionable_entry_points']:,} assigned\n{temporal['evaluable_entry_points']:,} evaluable",TEAL),
           ('Regions 2 and 10',f"{geographic['actionable_entry_points']:,} assigned\n{geographic['evaluable_entry_points']:,} evaluable",GOLD)]
    for x,(title,label,color) in zip(centers,specs):
        panel(ax,x-.139,.18,.278,.20,title,label,color,heading=9.6)
    ax.text(.5,.075,'3,620 eligible entries outside the active partitions',ha='center',color=GRAY,fontsize=8.7)
    save(fig,out/'Figure_1_Cohort_Flow')


def budget_plot(out, data):
    fig, axes=plt.subplots(1,2,figsize=(7.55,3.25),layout='constrained',sharey=True)
    labels=(('count_hits','PFAS count',TEAL,'o','-'),('hierarchical_logistic_hits','Hierarchical model',BLUE,'s','-'),
            ('gradient_boosted_hits','Boosting',GOLD,'^','-'),('random_expected_hits','Random expectation',GRAY,None,'--'))
    for letter, ax, cohort, title in zip('ab',axes,COHORTS,TITLES):
        rows=[row for row in data if row['cohort']==cohort]
        x=[float(row['budget_percent']) for row in rows]
        ax.axvline(20,color='#cad2d7',lw=1.3,zorder=0)
        for key,label,color,marker,line in labels:
            ax.plot(x,[float(row[key]) for row in rows],color=color,label=label,marker=marker,ms=3.0,lw=1.5,ls=line)
        ax.set(title=f'{letter}   {title}', xlabel='Nominal retest allocation (%)',xlim=(0,101),ylim=(0,72))
        ax.set_xticks([0,20,40,60,80,100]); ax.grid(axis='y',color='#e0e6e9',lw=.55)
    axes[0].set_ylabel('Positive entry points detected')
    axes[1].legend(frameon=False,fontsize=7.3,loc='lower right')
    save(fig,out/'Figure_2_Budget_Yield')


def calibration(out, data):
    fig, axes=plt.subplots(1,2,figsize=(7.45,3.15),layout='constrained',sharex=True,sharey=True)
    for letter, ax, cohort, title in zip('ab',axes,COHORTS,TITLES):
        rows=[row for row in data if row['cohort']==cohort and row['policy']=='hierarchical_logistic']
        x=[int(row['quintile']) for row in rows]
        ax.plot(x,[100*float(row['observed_fraction']) for row in rows],label='Observed positive fraction',color=TEAL,marker='o',ms=4)
        ax.plot(x,[100*float(row['mean_frozen_probability']) for row in rows],label='Mean model probability',color=BLUE,marker='s',ms=4,ls='--')
        ax.set(title=f'{letter}   {title}',xlabel='Frozen risk quintile',xticks=x,ylim=(0,8))
        ax.grid(axis='y',color='#e0e6e9',lw=.55)
    axes[0].set_ylabel('Percentage of entry points')
    axes[0].legend(frameon=False,fontsize=7.3,loc='upper left')
    save(fig,out/'Figure_4_Calibration')


def graphical_abstract(out, summary):
    fig,ax=plt.subplots(figsize=(13.4,5.4))
    fig.subplots_adjust(left=.025,right=.975,bottom=.025,top=.975)
    ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
    ax.text(.5,.9,'Prioritizing PFOA and PFOS retests in U.S. drinking water',ha='center',weight='bold',fontsize=19,color=INK)
    panel(ax,.028,.43,.269,.33,'First monitoring visit','Both targets below 4 ng/L\nCount other PFAS detected',BLUE,heading=15,body=12)
    panel(ax,.365,.43,.269,.33,'Equal retest capacity','Pool by region, source, and month\nNominal 20% allocation',TEAL,heading=15,body=12)
    temporal, geographic = (summary[key] for key in COHORTS)
    description = (f"{temporal['count_hits']} versus {temporal['random_expected_hits']:.2f} expected in 2025\n"
                   f"{geographic['count_hits']} versus {geographic['random_expected_hits']:.2f} in withheld regions")
    panel(ax,.703,.43,.269,.33,'Observed follow-up',description,GOLD,heading=15,body=12)
    for start,stop in [(.31,.351),(.647,.690)]:
        ax.annotate('',xy=(stop,.598),xytext=(start,.598),arrowprops={'arrowstyle':'->','lw':1.7,'color':GRAY})
    ax.text(.5,.26,'Detections under the count rule compared with expected detections under uniform random retesting',ha='center',fontsize=12,color=INK)
    ax.text(.5,.14,'Missing follow-up leaves the gain across all eligible points uncertain.',ha='center',fontsize=10.5,color=GRAY)
    fig.savefig(out/'Graphical_Abstract.png',dpi=155,facecolor='white')
    fig.savefig(out/'Graphical_Abstract.pdf',facecolor='white')
    plt.close(fig)


def number_or_text(value):
    if value is None or value == '':
        return None
    if isinstance(value,(int,float)):
        return value
    try:
        if value.startswith('0') and len(value)>1 and value[1].isdigit():
            return value
        return int(value)
    except ValueError:
        try:
            return float(value)
        except ValueError:
            return value


def write_tables(root, tables):
    workbook=Workbook()
    workbook.remove(workbook.active)
    for key,(header,rows) in tables.items():
        with (root/(key+'.csv')).open('w',newline='',encoding='utf-8') as fp:
            writer=csv.writer(fp,lineterminator='\n'); writer.writerow(header); writer.writerows(rows)
        sheet=workbook.create_sheet(key[:31]); sheet.append(header)
        for row in rows:
            sheet.append([number_or_text(value) for value in row])
        sheet.freeze_panes='B2'; sheet.auto_filter.ref=sheet.dimensions
        sheet.row_dimensions[1].height=29
        for cell in sheet[1]:
            cell.fill=PatternFill('solid',fgColor='24577B')
            cell.font=Font(color='FFFFFF',bold=True)
            cell.alignment=Alignment(wrap_text=True,vertical='center')
        for column in sheet.iter_cols():
            length=max(len(str(cell.value or '')) for cell in column)
            sheet.column_dimensions[get_column_letter(column[0].column)].width=min(max(length+3,13),63)
    workbook.save(root/'PFAS_Study_Tables.xlsx')


def make_tables(primary, secondary, bounds, results):
    names=['2025 temporal', 'Regions 2 and 10', 'Nested 2025 geographic']
    keylist=(*COHORTS,'geographic_forward_slice')
    ledger=[(names[i],a['roster_entry_points'],a['actionable_entry_points'],a['evaluable_entry_points'],
              a['evaluable_water_systems'],a['positive_entry_points'],a['positive_water_systems'],a['retest_slots'])
             for i,a in enumerate(primary[key] for key in keylist)]
    outcomes=[]
    for key,name in zip(keylist,names):
        a=primary[key]
        outcomes.append((name,a['retest_slots'],a['random_expected_hits'],
                         *(a['policies'][p]['hits'] for p in ('count','context_count','hierarchical_logistic','gradient_boosted')),
                         a['policies']['hierarchical_logistic']['gain_over_count_per_100'],
                         a['interval_primary_gain_per_100']['lower_95'],a['interval_primary_gain_per_100']['upper_95']))
    missing=[]
    for key,name in zip(COHORTS,names):
        s,b=secondary[key]['full_roster'],bounds[key]
        missing.append((name,s['actionable_entries'],s['slots'],s['unknown_selected'],s['unknown_other'],
                        b['paired_lower_per_100'],b['paired_upper_per_100'],s['lower_per_100'],s['upper_per_100'],
                        s['min_unselected_unknown_positives_to_erase_gain_if_no_selected_unknown_positives']))
    metrics=read_csv(results/'probability_metrics.csv')
    table4=[tuple(row.values()) for row in metrics if row['cohort'] in COHORTS]
    tables={
      'Table_1_Cohorts': (['Cohort','Roster entries','Actionable entries','Evaluable entries','Evaluable utilities','Positives','Positive utilities','Retest slots'],ledger),
      'Table_2_Decision_Yield': (['Cohort','Retest slots','Expected random hits','Count hits','Context count hits','Hierarchical model hits','Boosting hits','Model minus count per 100','Lower 95%','Upper 95%'],outcomes),
      'Table_3_Missing_Followup': (['Cohort','Full actionable roster','Full roster slots','Unknown count-selected','Unknown count-unselected','Model minus count lower per 100','Model minus count upper per 100','Count minus random lower per 100','Count minus random upper per 100','Minimum unselected positives to erase gain'],missing),
      'Table_4_Probability_Metrics': (list(metrics[0]),table4),
    }
    sec_rows=[(name,s['count_hits'],s['slots'],s['random_expected_hits'],s['count_to_random_yield_ratio'],s['gain_per_100'],s['interval']['lower_95'],s['interval']['upper_95'])
              for name,s in zip(names,(secondary[k] for k in COHORTS))]
    tables['Table_S1_Count_vs_Random']=(['Cohort','Count hits','Slots','Expected random hits','Count to expected ratio','Extra detections per 100','Lower 95%','Upper 95%'],sec_rows)
    for key, filename in [('Table_S2_Budget_Curve','budget_curve'),('Table_S3_Sensitivities','sensitivities'),('Table_S4_Followup_Flow','evaluation_flow'),('Table_S5_Calibration_Bins','calibration_bins'),('Table_S6_Retest_Pools','retreatment_pools')]:
        records=read_csv(results/(filename+'.csv'))
        tables[key]=list(records[0]),[tuple(r.values()) for r in records]
    return tables


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('phase1-summary','phase4-results','secondary-results','output'):
        parser.add_argument(f'--{name}',type=Path,required=True)
    args=parser.parse_args()
    figures=args.output/'figures'; tables=args.output/'tables'
    for d in (figures,tables): d.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'text.color':INK,'axes.labelcolor':INK,
                         'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    primary=read_json(args.phase4_results/'primary_and_geographic_results.json')
    bounds=read_json(args.phase4_results/'missing_followup_bounds.json')
    secondary=read_json(args.secondary_results)['cohorts']
    flow(figures,read_json(args.phase1_summary),primary)
    budget_plot(figures,read_csv(args.phase4_results/'budget_curve.csv'))
    calibration(figures,read_csv(args.phase4_results/'calibration_bins.csv'))
    graphical_abstract(figures,secondary)
    write_tables(tables,make_tables(primary,secondary,bounds,args.phase4_results))


if __name__=='__main__':
    main()
