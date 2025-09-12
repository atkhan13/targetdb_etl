from pathlib import Path
import logging
import importlib
import pandas as pd
import scipy.stats as sc
import re
import numpy as np
import math

def norm_min_max(df, df_min=0.0, df_max=1.0):
    """
    Normalize values in a DataFrame or Series using min-max scaling.

    Args
    -----
    df : pandas.DataFrame or pandas.Series
        Input values to normalize.
    df_min : float, optional
        Minimum value of the original range (default: 0.0).
    df_max : float, optional
        Maximum value of the original range (default: 1.0).

    Returns
    -----
    pandas.DataFrame
        Normalized values in the range [0, 1].
    """
    return ((df - df_min) * 1.0 / (df_max - df_min)).clip(0, 1)


def norm_min_median(df, median):
    """
    Normalize values in a DataFrame or Series using the median as the upper bound.

    Args
    -----
    df : pandas.DataFrame or pandas.Series
        Input values to normalize.
    median : float
        The median value used as the scaling denominator.

    Returns
    -------
    pandas.DataFrame or pandas.Series
        Normalized values in the range [0, 1].
    """
    return ((df - 0) * 1.0 / (median - 0)).clip(0, 1)

def get_chemistry_qual_score(row):
    """
    Function to get the quality score from chemistry category

    Args
    -----
    row: Record
        Row in chemsitry dataframe 
    
    Returns
    ---
    int which represents the quality score
    """
    if row['bindingdb_potent_phase2_count'] > 0:
        return 1
    elif row['chembl_bioactives_great_selectivity_count'] > 0:
        return 0.8
    elif row['chembl_bioactives_good_selectivity_count'] > 0:
        return 0.7
    elif row['chembl_bioactives_moderate_selectivity_count'] > 0:
        return 0.6
    elif row['chembl_potent_count'] > 0:
        return 0.3
    elif row['bindingdb_potent_count'] > 0:
        return 0.3
    else:
        return 0 

def get_safety_exp_score(row):
    """
    Function to get the score from safety expression

    Args
    -----
    row: Record
        Row in safety dataframe 
    
    Returns
    -----
    1 if there is an alery in heart, kidney, liver, nan if all valus are null, and 0 otherwise
    """

    if row[['heart_alert', 'kidney_alert', 'liver_alert']].any():
        return 1
    elif row[['heart_alert', 'kidney_alert', 'liver_alert']].isna().all():
        return np.nan
    else:
        return 0


class TargetScores:
    """
    Class to calculate target scores

    TargetDB scores a target across 7 different categories: structural information, druggability,
    chemistry, biology, disease, genetic association, and safety. These scores extend to a quality 
    score as well which tell you the quality of the data gathered for some of the categories.
    Here we calculate the scores for each of these categories by using SQL statements to extract the
    relevant information from the PostgreSQL database. The data is then saved to three separate
    tables in Postgres: one for the target scores, one for the quality scores, and one table
    which saves the properties that were used to help calculate these scores.
    """

    def __init__(self, pg_hook, logger=None):
        """
        Initializing the TargetScores class.

        Args
        ---
        pg_hook: PostgresHook
            Interacts with Postgres
        param logger: Optional logger instance; if not provided, a default logger is created.
        """
        if logger is None:
            logger = logging.getLogger(__name__)
            logger.setLevel(logging.INFO)
        self._logger = logger
        self.pg_hook = pg_hook
        self.scores = pd.DataFrame()
        self.score_components = pd.DataFrame()
        self.score_quality = pd.DataFrame()

    def get_scores(self):
        """
        Score each target across the 7 different categories. 
        
        Separate functions are called for each category. In each of these functions a dataframe 
        is produced with the scores and is merged to the existing dataframe which initially has the 
        IDs from the list_feature table.

        Notes
        -----
        - This function relies on mergeing data at the level of those with the same list_feature_id from the
        list_feature table. Because of this it is necessary to run the list_features.py script first in the main
        etl_pipeline DAG. 
        - Developers that want to change the scoring based on new pieces of information or add categories to scoring are
        encouraged to either add a new function for a new vategory or to alter the SQL statements for a category to capture
        new information.
        """
        connection = self.pg_hook.get_conn()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT list_feature_id, target_id FROM list_feature"
        )
        self.scores = pd.concat([self.scores, pd.DataFrame(cursor.fetchall())], ignore_index=True)
        self.scores = self.scores.rename(columns={0: "list_feature_id", 1: 'target_id'})
        self.score_components = self.scores.copy()
        self.score_quality = self.scores.copy()
        
        self.get_structure_score(cursor)
        self.get_druggability_score(cursor)
        self.get_chem_score(cursor)
        self.get_bio_score(cursor)
        self.get_disease_score(cursor)
        self.get_genetic_score(cursor)
        self.get_safety_score(cursor)

        self.scores.to_sql('target_score', self.pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=True, index_label='score_id')
        cursor.execute(
            """
                ALTER TABLE target_score ADD PRIMARY KEY (score_id);
            """
        )
        self.score_components.to_sql('target_score_component', self.pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=True, index_label='component_id')
        cursor.execute(
            """
                ALTER TABLE target_score_component ADD PRIMARY KEY (component_id);
            """
        )
        self.score_quality.to_sql('target_score_quality', self.pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=True, index_label='quality_id')
        cursor.execute(
            """
                ALTER TABLE target_score_quality ADD PRIMARY KEY (quality_id);
            """
        )
        connection.close()
    def get_structure_score(self, cursor):
        """
        Function to calculate the strucrture scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """

        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT list_feature_id, pdb_total_count, proportion_sequence_covered, proportion_domain_covered
                FROM list_feature
            """
        )
        structure_info_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])

        #Data calculated from Postgres information used to score target
        structure_info_df['pdb_count_score'] = [1 if count >= 3 else 0 for count in structure_info_df.pdb_total_count]

        struct_info_components = structure_info_df[
            ['list_feature_id', 'proportion_sequence_covered', 'proportion_domain_covered', 'pdb_count_score']]
        
        #Score calculated from mean of chosen properties
        structure_info_df = structure_info_df.fillna(0)
        structure_info_df['struct_info_score'] = structure_info_df[['proportion_sequence_covered', 'proportion_domain_covered', 'pdb_count_score']].mean(axis=1)
        
        #Extracting properties to merge into dataframe
        struct_info_score = structure_info_df[['list_feature_id', "struct_info_score"]]
        
        self.scores = pd.merge(self.scores, struct_info_score, on = 'list_feature_id', how = 'left')
        self.score_components = pd.merge(self.score_components, struct_info_components, on='list_feature_id', how='left')
        self._logger.info("Structural information complete")
    def get_druggability_score(self, cursor):
        """
        Function to calculate the druggability scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """
        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT list_feature_id, pdb_sites_tractable, pdb_sites_druggable, avg_druggability_score
                FROM list_feature
            """
        )
        druggability_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])

        #Data calculated from Postgres information used to score target
        druggability_df['has_tractable_sites'] = [1 if count >= 1 else 0 for count in druggability_df.pdb_sites_tractable]
        druggability_df['has_druggable_sites'] = [1 if count >= 1 else 0 for count in druggability_df.pdb_sites_druggable]
        druggability_df['domain_drug_score'] = druggability_df[['has_tractable_sites', 'has_druggable_sites']].mean(axis=1)
        
        #Components that are used to calculate score
        druggability_components = druggability_df[['list_feature_id', 'avg_druggability_score', 'domain_drug_score']]

        #Score calculated from mean of chosen properties
        druggability_df = druggability_df.fillna(0)
        druggability_df['druggability_score'] = druggability_df[['avg_druggability_score', 'domain_drug_score']].mean(axis=1)

        #Extracting properties to merge into dataframe
        score_df = druggability_df[['list_feature_id', 'druggability_score']]
        print(score_df)
        self.scores = pd.merge(self.scores, score_df, on='list_feature_id', how='left')
        self.score_quality = pd.merge(self.score_quality, score_df, on='list_feature_id', how='left')
        self.score_components = pd.merge(self.score_components, druggability_components, on='list_feature_id', how='left')

        self._logger.info("Druggability information complete")
    def get_chem_score(self, cursor):
        """
        Function to calculate the chemistry scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """
        
        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT 
                    list_feature_id, bindingdb_potent_count, bindingdb_potent_phase2_count, chembl_potent_count,
                    chembl_bioactives_moderate_selectivity_count, chembl_bioactives_good_selectivity_count,
                    chembl_bioactives_great_selectivity_count
                FROM list_feature
            """
        )
        chem_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])

        #Data calculated from Postgres information used to score target
        chem_df['bindingdb_potent'] = norm_min_max(np.log(pd.to_numeric(chem_df.bindingdb_potent_count, errors='coerce')), df_max=8)
        chem_df['bindingdb_potent_log'] = norm_min_median(np.log(pd.to_numeric(chem_df.bindingdb_potent_count, errors='coerce')), median=3.13)
        chem_df['bindingdb_phase2'] = norm_min_max(np.log(pd.to_numeric(chem_df.bindingdb_potent_phase2_count, errors='coerce')), df_max=4.7)
        chem_df['chembl_potent'] = norm_min_max(np.log(pd.to_numeric(chem_df.chembl_potent_count, errors='coerce')), df_max=8)
        chem_df['chembl_potent_log'] = norm_min_median(np.log(pd.to_numeric(chem_df.chembl_potent_count, errors='coerce')),
                                                            median=2.64)
        chem_df['chembl_selective_m'] = norm_min_max(
            np.log(pd.to_numeric(chem_df.chembl_bioactives_moderate_selectivity_count, errors='coerce')), df_max=7)
        chem_df['chembl_selective_g'] = norm_min_max(np.log(pd.to_numeric(chem_df.chembl_bioactives_good_selectivity_count, errors='coerce')),
                                                          df_max=7)
        chem_df['chembl_selective_e'] = norm_min_max(
            np.log(pd.to_numeric(chem_df.chembl_bioactives_great_selectivity_count, errors='coerce')), df_max=7)
        
        #Components that are used to calculate score
        chem_components = chem_df[['list_feature_id', 'bindingdb_potent', 'bindingdb_phase2', 'chembl_potent', 'chembl_selective_m', 'chembl_selective_g', 'chembl_selective_e']]
        
        #Calls get_chemistry_qual_score function to get quality score
        chem_df['chemistry_qual_score'] = chem_df.apply(get_chemistry_qual_score, axis=1)
        
        #Score calculated from mean of chosen properties
        chem_score_df = chem_df[['chembl_potent_log', 'bindingdb_potent_log']]
        chem_score_df = chem_score_df.fillna(0)
        chem_df['chemistry_score'] = chem_score_df.mean(axis=1)

        self.score_components = pd.merge(self.score_components, chem_components, on='list_feature_id', how='left')
        self.score_quality = pd.merge(self.score_quality, chem_df[['list_feature_id', 'chemistry_qual_score']], on='list_feature_id', how='left')
        self.scores = pd.merge(self.scores, chem_df[['list_feature_id', 'chemistry_score']], on='list_feature_id', how='left')
        
        self._logger.info("Chemistry information complete")
    def get_bio_score(self, cursor):
        """
        Function to calculate the biology scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """

        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT 
                    list_feature_id, avg_expression_level, num_protein_variants, mouse_genotype_count, pathway_count
                FROM list_feature
            """
        )
        bio_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])

        #Data calculated from Postgres information used to score target
        bio_df = bio_df.fillna(0)
        bio_df['bio_escore'] = [1 if int(exp) > 0 else 0 for exp in bio_df.avg_expression_level]
        bio_df['bio_vscore'] = [1 if int(var) > 0 else 0 for var in bio_df.num_protein_variants]
        bio_df['bio_gscore'] = [1 if int(gen) > 0 else 0 for gen in bio_df.mouse_genotype_count]
        bio_df['bio_pscore'] = [1 if int(path) > 0 else 0 for path in bio_df.pathway_count]

        #Score calculated from mean of chosen properties
        bio_df['bio_score'] = bio_df[['bio_escore', 'bio_vscore', 'bio_gscore', 'bio_pscore']].mean(axis=1)

        #Extracting properties to merge into dataframe
        bio_score = bio_df[['list_feature_id', 'bio_score']]
        bio_components = bio_df[['list_feature_id', 'bio_escore', 'bio_vscore', 'bio_gscore', 'bio_pscore']]    

        self.scores = pd.merge(self.scores, bio_score, on='list_feature_id', how='left')
        self.score_components = pd.merge(self.score_components, bio_components, on='list_feature_id', how='left')
        self._logger.info("Biology information complete")
    def get_disease_score(self, cursor):
        """
        Function to calculate the disease scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """
        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT 
                    list_feature_id, ot_num_disease_areas, ot_max_overall_score
                FROM list_feature
            """
        )
        disease_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])

        #Data calculated from Postgres information used to score target
        disease_df['disease_ascore'] = (np.array([1 if num_disease > 0 else 0 for num_disease in disease_df.ot_num_disease_areas]) + 
                                        np.array([1 if num_disease > 1 else 0 for num_disease in disease_df.ot_num_disease_areas])) / 2
        
        disease_components = disease_df[['list_feature_id', 'ot_max_overall_score', 'disease_ascore']]
        disease_df = disease_df.fillna(0)
        #Score calculared from chosen properties
        disease_df['disease_score'] = (disease_df.ot_max_overall_score * 2 + disease_df.disease_ascore ) / 3

        self.score_components = pd.merge(self.score_components, disease_components, on='list_feature_id', how='left')
        self.scores = pd.merge(self.scores, disease_df[['list_feature_id', 'disease_score']], on='list_feature_id', how='left')

        self._logger.info("Disease information complete")

    def get_genetic_score(self, cursor):
        """
        Function to calculate the genetic scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """
        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT 
                    list_feature_id, gwas_upstream_count, gwas_downstream_count, gwas_snp_count, total_gwas_sig, ot_genetic_association_max_count,
                    ot_max_genetic_association, ot_top_10_avg_score
                FROM list_feature
            """
        )
        genetic_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        #Data calculated from Postgres information used to score target
        genetic_df['gwas_total_count'] = genetic_df['gwas_upstream_count'] + genetic_df['gwas_downstream_count'] + genetic_df['gwas_snp_count']

        genetic_df['genetic_norm'] = norm_min_max(np.log2(pd.to_numeric(genetic_df.ot_genetic_association_max_count.replace(0, 0.0001), errors='coerce')),
                                                   df_max=5)
        genetic_df['gen_gscore'] = norm_min_max(np.log10(pd.to_numeric(genetic_df.gwas_total_count * 10, errors='coerce')), df_min=0, df_max=2)
        genetic_df['gen_gqualscore'] = genetic_df.total_gwas_sig / genetic_df.gwas_total_count
        genetic_df['gen_ascore'] = genetic_df.ot_max_genetic_association* genetic_df.genetic_norm
        genetic_df['gen_aqualscore'] = genetic_df.ot_top_10_avg_score

        #Extracting properties to merge into dataframe
        genetic_components = genetic_df[['list_feature_id', 'gen_ascore', 'gen_gscore', 'gen_gqualscore', 'gen_aqualscore', 'genetic_norm']]
        #Scores calculated from mean of chosen properties
        genetic_df = genetic_df.fillna(0)
        genetic_df['genetic_score'] = genetic_df[['gen_gscore', 'gen_ascore']].mean(axis=1)
        genetic_df['genetic_score_qual'] = genetic_df[['gen_gqualscore', 'gen_aqualscore']].mean(axis=1)

        self.score_components = pd.merge(self.score_components, genetic_components, on='list_feature_id', how='left')
        self.scores = pd.merge(self.scores, genetic_df[['list_feature_id', 'genetic_score']], on='list_feature_id', how='left')
        self.score_quality = pd.merge(self.score_quality, genetic_df[['list_feature_id', 'genetic_score_qual']], on='list_feature_id', how='left')

        self._logger.info("Genetic information complete")
    def get_safety_score(self, cursor):
        """
        Function to calculate the safety scores for targets

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        
        """
        #Data from Postgres used to calculate score
        cursor.execute(
            """
                SELECT 
                    list_feature_id, heart_alert, liver_alert, kidney_alert, mouse_genotype_count, mouse_homozygous_normal_count,
                    mouse_homozygous_lethal_count, mouse_heterozygous_normal_count, mouse_heterozygous_lethal_count, avg_brain_level
                FROM list_feature
            """
        )
        safety_df = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])

        #Data calculated from Postgres information used to score target
        safety_df['safe_escore'] = safety_df.apply(get_safety_exp_score, axis=1)
        safety_df['safe_gscore'] = ((safety_df.mouse_homozygous_lethal_count.fillna(0) * 
                                    2 + safety_df.mouse_heterozygous_lethal_count.fillna(0) - 
                                    safety_df.mouse_heterozygous_normal_count.fillna(0) - 
                                    2 * safety_df.mouse_homozygous_normal_count.fillna(0)) / 
                                    safety_df.mouse_genotype_count).clip(0,1)
        safety_df['n_genotypes'] = norm_min_max(np.log(pd.to_numeric(safety_df.mouse_genotype_count, errors='coerce')), df_max=6)

        #Extracting properties to merge into dataframe
        safety_components = safety_df[['list_feature_id', 'safe_gscore', 'safe_escore', 'n_genotypes', 'heart_alert', 'kidney_alert', 'liver_alert', 'avg_brain_level']]
        safety_df = safety_df.fillna(0)

        brain_levels = []
        #cores calculated from chosen properties
        safety_df['safety_score'] = (safety_df.n_genotypes + [0.3 if val == 'Low' or val == 'Medium' or val == 'High' else 0 for val in safety_df.avg_brain_level]).clip(0, 1) 
        safety_df['safety_qual'] = safety_df[['safe_gscore', 'safe_escore']].mean(axis=1)
        
        self.score_components = pd.merge(self.score_components, safety_components, on='list_feature_id', how='left')
        self.scores = pd.merge(self.scores, safety_df[['list_feature_id', 'safety_score']], on='list_feature_id', how='left')
        self.score_quality = pd.merge(self.score_quality, safety_df[['list_feature_id', 'safety_qual']], on='list_feature_id', how='left')  
        self._logger.info("Safety information complete")                                                          