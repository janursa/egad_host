import scanpy as sc
import numpy as np
import pandas as pd
from scipy import stats

a = sc.read_h5ad('/vol/projects/jnourisa/egad/external/scHeurekaBench/scheurekabench/benchmark/scdata/paper7/data/processed_MuSC_data.h5ad')
a.var_names = a.var['SYMBOL'].astype(str)
a.var_names_make_unique()

ribo_biogenesis = ['FBL','NOP56','NOP58','NCL','DDX21','BOP1','PES1','WDR12','RRS1',
                    'NAT10','UTP20','UTP4','UTP14A','WDR43','RRP1','RRP1B','NOP14',
                    'MPHOSPH10','DKC1','GNL3','NPM1','MYBBP1A','SURF6','RRP9','EXOSC10']
senescence = ['CDKN1A','CDKN2A','TP53','GLB1','SERPINE1','IL6','IL1B','CXCL8','CXCL1',
              'CXCL2','MMP1','MMP3','IGFBP3','IGFBP7','TNFRSF10C','LMNB1']  # LMNB1 down in senescence

ribo_present = [g for g in ribo_biogenesis if g in a.var_names]
sen_present = [g for g in senescence if g in a.var_names]
print('ribo genes found:', len(ribo_present), ribo_present)
print('sen genes found:', len(sen_present), sen_present)

sc.tl.score_genes(a, ribo_present, score_name='ribo_biogenesis_score')
sc.tl.score_genes(a, [g for g in sen_present if g!='LMNB1'], score_name='senescence_score')
if 'LMNB1' in a.var_names:
    a.obs['LMNB1_expr'] = np.asarray(a[:, 'LMNB1'].X.todense()).flatten()

# correlation ribo vs senescence, all cells
r, p = stats.spearmanr(a.obs['ribo_biogenesis_score'], a.obs['senescence_score'])
print(f'\nSpearman corr ribo-biogenesis vs senescence (all cells): r={r:.3f}, p={p:.2e}')

# age comparison
for score in ['ribo_biogenesis_score','senescence_score']:
    young = a.obs.loc[a.obs.Age_bin=='young', score]
    old = a.obs.loc[a.obs.Age_bin=='old', score]
    u, p = stats.mannwhitneyu(old, young)
    print(f'{score}: young mean={young.mean():.4f}, old mean={old.mean():.4f}, MWU p={p:.2e}')

if 'LMNB1_expr' in a.obs:
    young = a.obs.loc[a.obs.Age_bin=='young','LMNB1_expr']
    old = a.obs.loc[a.obs.Age_bin=='old','LMNB1_expr']
    u,p = stats.mannwhitneyu(old, young)
    print(f'LMNB1: young mean={young.mean():.4f}, old mean={old.mean():.4f}, MWU p={p:.2e}')

# correlation within old cells only
old_mask = a.obs.Age_bin=='old'
r_old, p_old = stats.spearmanr(a.obs.loc[old_mask,'ribo_biogenesis_score'], a.obs.loc[old_mask,'senescence_score'])
print(f'\nSpearman corr within OLD cells: r={r_old:.3f}, p={p_old:.2e}')
r_young, p_young = stats.spearmanr(a.obs.loc[~old_mask,'ribo_biogenesis_score'], a.obs.loc[~old_mask,'senescence_score'])
print(f'Spearman corr within YOUNG cells: r={r_young:.3f}, p={p_young:.2e}')

# by annotation_level2 subtype x age
print('\nMean scores by subtype x age:')
print(a.obs.groupby(['annotation_level2','Age_bin'], observed=True)[['ribo_biogenesis_score','senescence_score']].mean())

a.obs[['Age_bin','annotation_level2','ribo_biogenesis_score','senescence_score']].to_csv('scores.csv')
print('\nSaved scores.csv')
