from pathlib import Path
import logging
import importlib
import pandas as pd
import scipy.stats as sc
import numpy as np
import re

def range_list(x):
    y = x.split(')"')
    ranges = []
    for val in y:
        val = val.split(',')
        try:
            val.remove('')
        except Exception as e:
            pass
        if len(val) != 2:
            continue
        start = re.sub('[^0-9]','', val[0])
        stop = re.sub('[^0-9]','', val[1])
        ranges.append((int(start), int(stop)))
    return ranges

class ListFeatures:

    """
    Class to calculate list of features for targets from various resources

    TargetDB has a list mode in which Users can search their target of interest and receive information
    about their target from the resources implemented in the ELT pipeline in list form. Here, we use SQL
    statements to gather the data that was tranformed in the PostgreSQL database, format it, and merge it
    into one large database that can then be directly used in the frontend. It is encouraged to look at the 
    Schema for the list_feature table to understand what data has been extracted

    """

    def __init__(self, pg_hook, logger=None):
        """
        Initializing the ListFeature class.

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
        self.df = pd.DataFrame()

    def get_features(self):
        """
        Get all the feature for targets from the various tables in the PostrgeSQL database

        This function calls a number of other functions that help extract and format the relevant
        data from each of the tables in the PostgreSQL database. It starts by getting all the targets 
        in the target table which is the table that helps identify all the potential human targets and
        the different ways to label them. In each function called, this table is then appended to with
        the features extracted. This table is then loaded onto Potgres.

        Notes
        -----
        - In all functions called, a left join is used to merge the dataframe created in the function to self.df dataframe.
        This is necessary because some targets in the target table will have no data in some of the resources. Without left join
        we would then lose these targets.
        - Developers that want to add new resources into this ETL pipeline are also encouraged to include this information in this 
        ListFeature class by adding an aditional function in this section to extract, format, and add their data to the dataframe
        """
        connection = self.pg_hook.get_conn()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT target_id, hgnc_id, uniprot_ids, symbol FROM target"
        )
        self.df = pd.concat([self.df, pd.DataFrame(cursor.fetchall())], ignore_index=True)
        self.df = self.df.rename(columns={0: "target_id", 1: "hgnc_id", 2: "uniprot_id", 3: "symbol"})
        print(self.df.shape)
        self.get_general_info(cursor)
        self.get_ot_association_info(cursor)
        self.get_gwas_info(cursor)
        self.get_pathway_info(cursor)
        self.get_ppi_info(cursor)
        self.get_mgi_info(cursor)
        self.get_clinical_info(cursor)
        self.get_tissue_exp_info(cursor)
        self.get_isoform_exp_info(cursor)
        self.get_drug_interaction_info(cursor)
        self.get_pdb_info(cursor)
        self.get_alphafold_info(cursor)
        self.get_pocket_info(cursor)
        self.get_chemical_probe_info(cursor)
        self.get_biomarker_info(cursor)
        self.get_celline_info(cursor)
        self.get_bindindb_info(cursor)
        self.get_chembl_info(cursor)
        
        self.df.to_sql('list_feature', self.pg_hook.get_sqlalchemy_engine(), if_exists='replace', index=True, index_label='list_feature_id')
        cursor.execute(
            """
                ALTER TABLE list_feature ADD PRIMARY KEY (list_feature_id);
            """
        )
        connection.close()
    def get_general_info(self, cursor):
        """
        Function to get data from uniprot table in Postgres

        Gene categories of target, length, number of isoforms, variants, dna binds,
        active sites, publications, and the protein families for target

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                WITH cat AS (
                    SELECT target_id, STRING_AGG(gene_category, ', ') AS gene_categories
                    FROM gene_category
                    GROUP BY target_id
                )

                SELECT u.target_id, c.gene_categories, u.length, u.num_isoforms AS num_protein_isoforms, u.num_variants AS num_protein_variants, u.num_dna_binds, u.num_active_sites, u.num_publications, u.protein_families
                    FROM uniprot AS u
                    FULL OUTER JOIN cat AS c
                        ON u.target_id = c.target_id
            """
        )
        gen_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, gen_data, on = 'target_id', how='left')
        print(self.df)
    def get_ot_association_info(self, cursor):
        """
        Function to get data from ot_association table in Postgres

        Max overall score for all diseases associated to target, top 10 diseases for target as well as top disease,
        maximum score in all different categories for evidence within Open Targets (affected pathway, animal model, 
        genetic association, known drug, literature, RNA expression, somatic mutations), number of diseases that
        have this max value, all the disease areas for the target and the total number of unique disease areas

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                WITH ranked_diseases AS (
                    SELECT 
                        target_id,
                        disease_id,
                        disease_name,
                        overall,
                        ROW_NUMBER() OVER (PARTITION BY target_id ORDER BY overall DESC) AS rn
                    FROM ot_association
                ),

                top10_avg AS (
                    SELECT target_id, AVG(overall) AS ot_top_10_avg_score
                    FROM ranked_diseases
                    WHERE rn <= 10
                    GROUP BY target_id
                ),

                top_diseases AS (
                    SELECT 
                        target_id,
                        STRING_AGG(disease_name, ', ' ORDER BY overall DESC) AS ot_top_10_diseases
                    FROM ranked_diseases
                    WHERE rn <= 10
                    GROUP BY target_id
                ),

                top_disease AS (
                    SELECT target_id, disease_name AS ot_top_disease
                    FROM ranked_diseases
                    WHERE rn = 1
                ),

                max_score AS (
                    SELECT 
                        target_id,
                        MAX(overall) AS ot_max_overall_score,
                        MAX(affected_pathway) AS ot_max_affected_pathway,
                        MAX(animal_model) AS ot_max_animal_model,
                        MAX(genetic_association) AS ot_max_genetic_association,
                        MAX(known_drug) AS ot_max_known_drug,
                        MAX(literature) AS ot_max_literature,
                        MAX(rna_expression) AS ot_max_rna_expression,
                        MAX(somatic_mutation) AS ot_max_somatic_mutation
                    FROM ot_association
                    GROUP BY target_id
                ),

                num_max AS (
                    SELECT
                        a.target_id,
                        COUNT(*) FILTER (WHERE a.overall = m.ot_max_overall_score) AS ot_overall_max_count,
                        COUNT(*) FILTER (WHERE a.affected_pathway = m.ot_max_affected_pathway) AS ot_affected_pathway_max_count,
                        COUNT(*) FILTER (WHERE a.animal_model = m.ot_max_animal_model) AS ot_animal_model_max_count,
                        COUNT(*) FILTER (WHERE a.genetic_association = m.ot_max_genetic_association) AS ot_genetic_association_max_count,
                        COUNT(*) FILTER (WHERE a.known_drug = m.ot_max_known_drug) AS ot_known_drug_max_count,
                        COUNT(*) FILTER (WHERE a.literature = m.ot_max_literature) AS ot_literature_max_count,
                        COUNT(*) FILTER (WHERE a.rna_expression = m.ot_max_rna_expression) AS ot_rna_expression_max_count,
                        COUNT(*) FILTER (WHERE a.somatic_mutation = m.ot_max_somatic_mutation) AS ot_somatic_mutation_max_count
                    FROM ot_association a
                    JOIN max_score m ON a.target_id = m.target_id
                    GROUP BY a.target_id
                ),

                count_diseases AS (
                    SELECT target_id, COUNT(*) as num_associations,
                        ROUND(COUNT(affected_pathway) * 1.0 / COUNT(*), 3) AS ot_proportion_affected_pathway,
                        ROUND(COUNT(animal_model) * 1.0 / COUNT(*), 3) AS ot_proportion_animal_model,
                        ROUND(COUNT(genetic_association) * 1.0 / COUNT(*), 3) AS ot_proportion_genetic_association,
                        ROUND(COUNT(known_drug) * 1.0 / COUNT(*), 3) AS ot_proportion_known_drug,
                        ROUND(COUNT(literature) * 1.0 / COUNT(*), 3) AS ot_proportion_literature,
                        ROUND(COUNT(rna_expression) * 1.0 / COUNT(*), 3) AS ot_proportion_rna_expression,
                        ROUND(COUNT(somatic_mutation) * 1.0 / COUNT(*), 3) AS ot_proportion_somatic_mutation
                    FROM ot_association
                    GROUP BY target_id
                ),

                disease_areas AS (
                    SELECT disease_id, disease_area
	                FROM ot_disease, UNNEST(string_to_array(therapeutic_area_names, '|')) AS disease_area
                ),

                disease_dat AS (
                    SELECT a.target_id, a.disease_id, d.disease_area
                    FROM ot_association AS a
                    LEFT JOIN disease_areas AS d
                        ON a.disease_id = d.disease_id
                ),

                count_disease_area AS (
                    SELECT target_id, COUNT(DISTINCT disease_area) AS ot_num_disease_areas
                    FROM disease_dat
                    GROUP BY target_id
                )

                SELECT 
                    c.target_id,
                    m.ot_max_overall_score,
                    t.ot_top_disease,
                    t10.ot_top_10_diseases,
                    at10.ot_top_10_avg_score,
                    da.ot_num_disease_areas,
                    m.ot_max_affected_pathway,
                    m.ot_max_animal_model,
                    m.ot_max_genetic_association,
                    m.ot_max_known_drug,
                    m.ot_max_literature,
                    m.ot_max_rna_expression,
                    m.ot_max_somatic_mutation,
                    nm.ot_overall_max_count,
                    nm.ot_affected_pathway_max_count,
                    nm.ot_animal_model_max_count,
                    nm.ot_genetic_association_max_count,
                    nm.ot_known_drug_max_count,
                    nm.ot_literature_max_count,
                    nm.ot_rna_expression_max_count,
                    nm.ot_somatic_mutation_max_count,
                    c.ot_proportion_affected_pathway,
                    c.ot_proportion_animal_model,
                    c.ot_proportion_genetic_association,
                    c.ot_proportion_known_drug,
                    c.ot_proportion_literature, 
                    c.ot_proportion_rna_expression, 
                    c.ot_proportion_somatic_mutation
                FROM count_diseases AS c
                LEFT JOIN top_disease AS t 
                    ON c.target_id = t.target_id
                LEFT JOIN count_disease_area AS da
                    ON c.target_id = da.target_id
                LEFT JOIN top_diseases AS t10
                    ON c.target_id = t10.target_id
                LEFT JOIN top10_avg AS at10
                    ON c.target_id = at10.target_id
                LEFT JOIN max_score AS m
                    ON c.target_id = m.target_id
                LEFT JOIN num_max AS nm
                    ON c.target_id = nm.target_id

            """      
        )
        assoc_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, assoc_data, on = 'target_id', how='left')
        print(self.df)
    def get_gwas_info(self, cursor):
        """
        Function to get data from gwas table in Postgres

        Total number of gwas hits with target as an upstream target, downstream target, or SNP hit,
        as well as total number of these hits with a recorded significant pvalue

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        gwas_data = pd.DataFrame(columns = ['target_id', 'gwas_upstream_count', 'gwas_downstream_count', 'gwas_snp_count'])
        i = 0
        cursor.execute(
            """
                WITH upstream AS(
                    SELECT COUNT(*) AS gwas_upstream_count, upstream_target_id
                    from gwas
                    GROUP BY upstream_target_id
                ),

                downstream AS (
                    SELECT COUNT(*) AS gwas_downstream_count, downstream_target_id
                    FROM gwas
                    GROUP BY downstream_target_id
                ),

                snp AS (
                    SELECT COUNT(*) AS gwas_snp_count, snp_target_id
                    FROM gwas
                    GROUP BY snp_target_id
                ),

                upstream_sig AS (
                    SELECT upstream_target_id AS target_id, COUNT(*) AS gwas_sig
                    FROM gwas
                    WHERE pvalue <= 0.000000005
                    GROUP BY upstream_target_id
                ),

                downstream_sig AS (
                    SELECT downstream_target_id AS target_id, COUNT(*) AS gwas_sig
                    FROM gwas
                    WHERE pvalue <= 0.000000005
                    GROUP BY downstream_target_id
                ),

                snp_sig AS (
                    SELECT snp_target_id AS target_id, COUNT(*) AS gwas_sig
                    FROM gwas
                    WHERE pvalue <= 0.000000005
                    GROUP BY snp_target_id
                ),

                combined AS (
                    SELECT target_id, gwas_sig FROM upstream_sig
                    UNION ALL
                    SELECT target_id, gwas_sig FROM downstream_sig
                    UNION ALL
                    SELECT target_id, gwas_sig FROM snp_sig
                ),

                sig AS (
                    SELECT target_id, SUM(gwas_sig) AS total_gwas_sig
                    FROM combined
                    GROUP BY target_id
                )

                SELECT t.target_id,
                        CASE
                            WHEN u.gwas_upstream_count IS NULL 
                            THEN 0
                            ELSE u.gwas_upstream_count
                        END,
                        CASE
                            WHEN d.gwas_downstream_count IS NULL
                            THEN 0
                            ELSE d.gwas_downstream_count
                        END,
                        CASE 
                            WHEN s.gwas_snp_count IS NULL
                            THEN 0
                            ELSE s.gwas_snp_count
                        END,
                        CAST(gs.total_gwas_sig AS INTEGER)
                FROM target AS t
                LEFT JOIN upstream AS u
                    ON t.target_id = u.upstream_target_id
                LEFT JOIN downstream AS d
                    ON t.target_id = d.downstream_target_id
                LEFT JOIN snp AS s
                    ON t.target_id = s.snp_target_id
                LEFT JOIN sig AS gs
                    ON t.target_id = gs.target_id
            """
        )
        gwas_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, gwas_data, on = 'target_id', how='left')
        print(self.df)
    def get_pathway_info(self, cursor):
        """
        Function to get data from pathway table in Postgres

        Total number of pathways recorded for target

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """

        cursor.execute(
            """
                SELECT target_id, COUNT(*) AS pathway_count 
                FROM pathway
                GROUP BY target_id;
            """
        )
        pathway_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, pathway_data, on = 'target_id', how='left')
        print(self.df)
    def get_ppi_info(self, cursor):
        """
        Function to get data from ppi, ppi_neurodegeneration, and ppi_alzheimers tables in Postgres

        The SQL statement used across these three tables are the exact same, so here we iterate through 
        each of these table names and carry out the same statement so as to not repeat redundant code.

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        table_names = ['ppi', 'ppi_alzheimers', 'ppi_neurodegeneration']

        for name in table_names:
            query =f"""
                    WITH a AS (SELECT 
                        target_id_a, (SELECT match[1]
                                        FROM regexp_matches(confidence_value, 'intact-miscore:([0-9.]+)') AS match) AS intact_miscore
                        FROM {name}),

                    a_grouped AS (
                        SELECT target_id_a AS target_id, MAX(intact_miscore) AS max_miscore, COUNT(target_id_a) AS num_interactors
                        FROM a
                        GROUP BY target_id_a
                    ),

                    a_grouped_final AS (
                        SELECT a.target_id, a.max_miscore, a.num_interactors, STRING_AGG(DISTINCT i.symbol_b, ',') AS highest_interactors
                        FROM a_grouped AS a
                        LEFT JOIN ppi AS i
                        ON a.target_id = i.target_id_a
                        WHERE(
                            (SELECT match[1]
                            FROM regexp_matches(i.confidence_value, 'intact-miscore:([0-9.]+)') AS match
                            ) = a.max_miscore
                        )
                        GROUP BY a.target_id, a.max_miscore, a.num_interactors
                    ),

                    b AS (
                        SELECT target_id_b, (SELECT match[1]
                                                FROM regexp_matches(confidence_value, 'intact-miscore:([0-9.]+)') AS match) AS intact_miscore
                        FROM {name}
                    ),

                    b_grouped AS (
                        SELECT target_id_b AS target_id, MAX(intact_miscore) AS max_miscore, COUNT(target_id_b) AS num_interactors
                        FROM b
                        GROUP BY target_id_b
                    ),

                    b_grouped_final AS (
                        SELECT b.target_id, b.max_miscore, b.num_interactors, STRING_AGG(DISTINCT i.symbol_a, ',') AS highest_interactors
                        FROM b_grouped AS b
                        LEFT JOIN ppi AS i
                        ON b.target_id = i.target_id_b
                        WHERE(
                            (SELECT match[1]
                            FROM regexp_matches(i.confidence_value, 'intact-miscore:([0-9.]+)') AS match
                        ) = b.max_miscore
                        )
                        GROUP BY b.target_id, b.max_miscore, b.num_interactors
                    )

                    SELECT
                    COALESCE(t1.target_id, t2.target_id) AS target_id,
                    GREATEST(COALESCE(t1.max_miscore::NUMERIC, 0), COALESCE(t2.max_miscore::NUMERIC, 0)) AS max_miscore_{name},
                    COALESCE(t1.num_interactors, 0) + COALESCE(t2.num_interactors, 0) AS num_interactors_{name},
                    CASE
                        WHEN COALESCE(t1.max_miscore::NUMERIC, 0) >= COALESCE(t2.max_miscore::NUMERIC, 0)
                        THEN t1.highest_interactors
                        ELSE t2.highest_interactors
                    END AS highest_interactors_{name}
                    FROM a_grouped_final t1
                    FULL OUTER JOIN b_grouped_final t2
                    ON t1.target_id = t2.target_id;
                """
            cursor.execute(query)
            ppi_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
            self.df = pd.merge(self.df, ppi_data, on = 'target_id', how='left')
            print(self.df)
    def get_mgi_info(self, cursor):
        """
        Function to get data from mouse_genotype table in Postgres

        Total numnber of entries for a target, number of entries from homozygous models
        resulting in normal phenotype or lethal phenotype, and number of entries from
        heterozygous models resulting in normal or lethal phenotypes

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                WITH genotypes AS (
                    SELECT target_id, COUNT(*) AS mouse_genotype_count
                    FROM mouse_genotype
                    GROUP BY target_id
                ),

                hom_norm AS (
                    SELECT target_id, COUNT(*) AS mouse_homozygous_normal_count
                    FROM mouse_genotype
                    WHERE phenotype_term = 'no abnormal phenotype detected'
                    AND allele_symbols NOT LIKE '%|%'
                    GROUP BY target_id
                ),

                het_norm AS (
                    SELECT target_id, COUNT(*) AS mouse_heterozygous_normal_count
                    FROM mouse_genotype
                    WHERE phenotype_term = 'no abnormal phenotype detected'
                    AND allele_symbols LIKE '%|%'
                    GROUP BY target_id
                ),

                hom_leth AS (
                    SELECT target_id, COUNT(*) AS mouse_homozygous_lethal_count
                    FROM mouse_genotype
                    WHERE (phenotype_term LIKE '%death%' OR phenotype_term LIKE '%lethal%')
                    AND allele_symbols NOT LIKE '%|%'
                    GROUP BY target_id
                ),

                het_leth AS (
                    SELECT target_id, COUNT(*) AS mouse_heterozygous_lethal_count
                    FROM mouse_genotype
                    WHERE (phenotype_term LIKE '%death%' OR phenotype_term LIKE '%lethal%')
                    AND allele_symbols LIKE '%|%'
                    GROUP BY target_id
                )

                SELECT 
                    g.target_id, 
                    g.mouse_genotype_count,
                    homn.mouse_homozygous_normal_count,
                    hetn.mouse_heterozygous_normal_count, 
                    homl.mouse_homozygous_lethal_count, 
                    hetl.mouse_heterozygous_lethal_count
                FROM genotypes AS g
                LEFT JOIN hom_norm AS homn
                    ON g.target_id = homn.target_id
                LEFT JOIN het_norm AS hetn
                    ON g.target_id = hetn.target_id
                LEFT JOIN hom_leth AS homl 
                    ON g.target_id = homl.target_id
                LEFT JOIN het_leth AS hetl
                    ON g.target_id = hetl.target_id
            """
        )
        mgi_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, mgi_data, on = 'target_id', how='left')
        print(self.df)
    def get_clinical_info(self, cursor):
        """
        Function to get data from human_variant table in Postgres

        Total number of clinical variants recorded for target, total number of variants recorded as benign,
        risk, pathogenic, and protective.

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """

        cursor.execute(
            """
                WITH total AS(
                    SELECT target_id, COUNT(*) AS num_variants
                    FROM human_variant
                    GROUP BY target_id
                ),

                benign AS (
                    SELECT target_id, COUNT(*) AS count_benign
                    FROM human_variant
                    WHERE LOWER(clinical_significance) LIKE '%benign%'
                    GROUP BY target_id
                ),

                risk AS (
                    SELECT target_id, COUNT(*) AS count_risk
                    FROM human_variant
                    WHERE LOWER(clinical_significance) LIKE '%risk%'
                    GROUP BY target_id
                ),

                pathogenic AS (
                    SELECT target_id, COUNT(*) AS count_pathogenic
                    FROM human_variant
                    WHERE LOWER(clinical_significance) LIKE '%pathogenic%'
                    GROUP BY target_id
                ),

                protective AS (
                    SELECT target_id, COUNT(*) AS count_protective
                    FROM human_variant
                    WHERE LOWER(clinical_significance) LIKE '%protective%'
                    GROUP BY target_id
                )

                SELECT t.target_id, t.num_variants AS num_clinvar_variants, b.count_benign, r.count_risk, pa.count_pathogenic, pr.count_protective
                FROM total AS t
                LEFT JOIN benign AS b
                    ON t.target_id = b.target_id
                LEFT JOIN risk AS r
                    ON t.target_id = r.target_id
                LEFT JOIN pathogenic AS pa
                    ON t.target_id = pa.target_id
                LEFT JOIN protective AS pr
                    ON t.target_id = pr.target_id
            """
        )
        clinical_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, clinical_data, on = 'target_id', how='left')
        print(self.df)
    def get_tissue_exp_info(self, cursor):
        """
        Function to get data from hpa_tissue table in Postgres

        An average value for each tissue type here is extracted as well as average overall expression, 
        standard deviation of expression, and true or false values if there is high expression in 
        the kidnery, liver, or heart.

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
            WITH tissue_list AS(
                SELECT target_id, ihc_tissue_name, COUNT(cell_type) AS num_cells,
                        AVG(
                            CASE level
                            WHEN 'Low' THEN 1
                            WHEN 'Medium' THEN 2
                            WHEN 'High' THEN 3
                            ELSE NULL
                            END
                        ) AS average_level
                FROM hpa_tissue
                GROUP BY ihc_tissue_name, target_id
            ),

            brain AS (
                SELECT target_id, AVG(average_level) AS avg_brain FROM tissue_list
                WHERE ihc_tissue_name IN ('Hippocampus', 'Caudate', 'Cerebral cortex', 'Cerebellum')
                GROUP BY target_id
            ),

            eye AS (
                SELECT target_id, AVG(average_level) AS avg_eye 
                FROM tissue_list
                WHERE (ihc_tissue_name = 'Eye')
                GROUP BY target_id
            ),

            endocrine AS(
                SELECT target_id, AVG(average_level) AS avg_endocrine
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Thyroid gland', 'Parathyroid gland', 'Adrenal gland', 'Pituitary gland')
                GROUP BY target_id
            ),

            respiratory AS (
                SELECT target_id, AVG(average_level) AS avg_respiratory
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Nasopharynx', 'Bronchus', 'Lung')
                GROUP BY target_id
            ),

            digestive AS (
                SELECT target_id, AVG(average_level) AS avg_digestive
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Oral mucosa', 'Salivary gland', 'Esophagus')
                GROUP BY target_id
            ),

            gastro AS (
                SELECT target_id, AVG(average_level) AS avg_gastro
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Stomach', 'Small intestine', 'Colon', 'Rectum', 'Duodenum')
                GROUP BY target_id
            ),

            liv_gal AS(
                SELECT target_id, AVG(average_level) AS avg_liv_gal
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Liver', 'Gallbladder')
                GROUP BY target_id
            ),

            pancreas AS (
                SELECT target_id, AVG(average_level) AS avg_pancreas
                FROM tissue_list
                WHERE (ihc_tissue_name = 'Pancreas')
                GROUP BY target_id
            ),

            kidney_bladder AS (
                SELECT target_id, AVG(average_level) AS avg_kidney_bladder
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Kidney', 'Urinary bladder')
                GROUP BY target_id
            ),

            male AS (
                SELECT target_id, AVG(average_level) AS avg_male
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Testos', 'Epididymis', 'Prostate', 'Seminal vesicle')
                GROUP BY target_id
            ),

            female AS (
                SELECT target_id, AVG(average_level) AS avg_female
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Vagina', 'Breast', 'Cervix', 'Endometrium',
                                            'Endometrium 1', 'Endometrium 2', 'Fallopian tube',
                                            'Ovary', 'Placenta')
                GROUP BY target_id
            ),

            muscle AS (
                SELECT target_id, AVG(average_level) AS avg_muscle
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Heart muscle', 'Skeletal muscle', 'Smooth muscle')
                GROUP BY target_id
            ),

            soft AS (
                SELECT target_id, AVG(average_level) AS avg_soft
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Soft tissue 1', 'Soft tissue 2', 'Adipose tissue')
                GROUP BY target_id
            ),

            skin AS (
                SELECT target_id, AVG(average_level) AS avg_skin
                FROM tissue_list
                WHERE ihc_tissue_name IN ('Skin', 'Skin 1', 'Skin 2')
                GROUP BY target_id
            ),

            bone_lymph AS (
                SELECT target_id, AVG(average_level) AS avg_bone_lymph
                FROM tissue_list 
                WHERE ihc_tissue_name IN ('Bone marrow', 'Appendix', 'Thymus',
                                            'Spleen', 'Lymph node', 'Tonsil')
                GROUP BY target_id
            ),

            avg_expression AS (
                SELECT
                    t.target_id,
                    CAST(ROUND(AVG(val)) AS numeric) AS avg_expression_level
                FROM tissue_list t
                LEFT JOIN brain b ON t.target_id = b.target_id
                LEFT JOIN eye e ON t.target_id = e.target_id
                LEFT JOIN endocrine en ON t.target_id = en.target_id
                LEFT JOIN respiratory r ON t.target_id = r.target_id
                LEFT JOIN digestive d ON t.target_id = d.target_id
                LEFT JOIN gastro g ON t.target_id = g.target_id
                LEFT JOIN liv_gal l ON t.target_id = l.target_id
                LEFT JOIN pancreas p ON t.target_id = p.target_id
                LEFT JOIN kidney_bladder k ON t.target_id = k.target_id
                LEFT JOIN male m ON t.target_id = m.target_id
                LEFT JOIN female f ON t.target_id = f.target_id
                LEFT JOIN muscle mu ON t.target_id = mu.target_id
                LEFT JOIN soft s ON t.target_id = s.target_id
                LEFT JOIN skin sk ON t.target_id = sk.target_id
                LEFT JOIN bone_lymph bl ON t.target_id = bl.target_id,
                LATERAL (
                    SELECT unnest(ARRAY[
                        b.avg_brain, e.avg_eye, en.avg_endocrine, r.avg_respiratory,
                        d.avg_digestive, g.avg_gastro, l.avg_liv_gal, p.avg_pancreas,
                        k.avg_kidney_bladder, m.avg_male, f.avg_female, mu.avg_muscle,
                        s.avg_soft, sk.avg_skin, bl.avg_bone_lymph
                    ]) AS val
                )
                WHERE val IS NOT NULL
                GROUP BY t.target_id
            ),

            stddev_expression AS (
                SELECT
                    t.target_id,
                    CAST(STDDEV(val) AS numeric) AS stddev_expression_level
                FROM tissue_list t
                LEFT JOIN brain b ON t.target_id = b.target_id
                LEFT JOIN eye e ON t.target_id = e.target_id
                LEFT JOIN endocrine en ON t.target_id = en.target_id
                LEFT JOIN respiratory r ON t.target_id = r.target_id
                LEFT JOIN digestive d ON t.target_id = d.target_id
                LEFT JOIN gastro g ON t.target_id = g.target_id
                LEFT JOIN liv_gal l ON t.target_id = l.target_id
                LEFT JOIN pancreas p ON t.target_id = p.target_id
                LEFT JOIN kidney_bladder k ON t.target_id = k.target_id
                LEFT JOIN male m ON t.target_id = m.target_id
                LEFT JOIN female f ON t.target_id = f.target_id
                LEFT JOIN muscle mu ON t.target_id = mu.target_id
                LEFT JOIN soft s ON t.target_id = s.target_id
                LEFT JOIN skin sk ON t.target_id = sk.target_id
                LEFT JOIN bone_lymph bl ON t.target_id = bl.target_id,
                LATERAL (
                    SELECT unnest(ARRAY[
                        b.avg_brain, e.avg_eye, en.avg_endocrine, r.avg_respiratory,
                        d.avg_digestive, g.avg_gastro, l.avg_liv_gal, p.avg_pancreas,
                        k.avg_kidney_bladder, m.avg_male, f.avg_female, mu.avg_muscle,
                        s.avg_soft, sk.avg_skin, bl.avg_bone_lymph
                    ]) AS val
                )
                WHERE val IS NOT NULL
                GROUP BY t.target_id
            ),

            kidney_value AS (
                SELECT t.target_id,
                    CASE 
                        WHEN (t.average_level > (a.avg_expression_level + s.stddev_expression_level)) OR t.average_level > 2.5
							THEN TRUE
						ELSE FALSE
					END AS kidney_alert,
					t.average_level AS kidney_value
                FROM tissue_list AS t
                LEFT JOIN avg_expression AS a
                    ON t.target_id = a.target_id
                LEFT JOIN stddev_expression AS s
                    ON t.target_id = s.target_id
                WHERE ihc_tissue_name = 'Kidney'
            ),

            liver_value AS (
                SELECT t.target_id,
                    CASE 
                        WHEN (t.average_level > (a.avg_expression_level + s.stddev_expression_level)) OR t.average_level > 2.5
							THEN TRUE
						ELSE FALSE
					END AS liver_alert,
					t.average_level AS liver_value
                FROM tissue_list AS t
                LEFT JOIN avg_expression AS a
                    ON t.target_id = a.target_id
                LEFT JOIN stddev_expression AS s
                    ON t.target_id = s.target_id
                WHERE ihc_tissue_name = 'Liver'
            ),

            heart_value AS (
                SELECT t.target_id,
                    CASE 
                        WHEN (t.average_level > (a.avg_expression_level + s.stddev_expression_level)) OR t.average_level > 2.5
							THEN TRUE
						ELSE FALSE
					END AS heart_alert,
					t.average_level AS heart_value
					FROM tissue_list AS t
					LEFT JOIN avg_expression AS a
						ON t.target_id = a.target_id
					LEFT JOIN stddev_expression AS s
						ON t.target_id = s.target_id
					WHERE ihc_tissue_name = 'Heart muscle'
            )

            SELECT DISTINCT t.target_id,
                CAST(av.avg_expression_level AS numeric),
                CAST(st.stddev_expression_level AS numeric),
                CASE ROUND(b.avg_brain)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_brain_level,
                CASE ROUND(e.avg_eye)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_eye_level,
                CASE ROUND(en.avg_endocrine)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_endocrine_tissue_level,
                CASE ROUND(r.avg_respiratory)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_respiratory_system_level,
                CASE ROUND(d.avg_digestive)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_digestive_tract_level,
                CASE ROUND(g.avg_gastro)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_gastrointestinal_tract_level,
                CASE ROUND(l.avg_liv_gal)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_liver_gallbladder_level,
                CASE ROUND(p.avg_pancreas)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_pancreas_level,
                CASE ROUND(k.avg_kidney_bladder)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_kidney_urinary_bladder_level,
                CASE ROUND(m.avg_male)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_male_tissue_level,
                CASE ROUND(f.avg_female)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_female_tissue_level,
                CASE ROUND(mu.avg_muscle)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_muscle_tissue_level,
                CASE ROUND(s.avg_soft)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_connective_soft_tissue_level,
                CASE ROUND(sk.avg_skin)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_skin_level,
                CASE ROUND(bl.avg_bone_lymph)
                    WHEN 1 THEN 'Low'
                    WHEN 2 THEN 'Medium'
                    WHEN 3 THEN 'High'
                    ELSE NULL
                END AS avg_bone_marrow_lymphoid_tissue_level,
                kv.kidney_alert,
                kv.kidney_value,
                lv.liver_alert,
                lv.liver_value,
                hv.heart_alert,
                hv.heart_value
            FROM tissue_list AS t
            LEFT JOIN avg_expression AS av
                ON t.target_id = av.target_id
            LEFT JOIN stddev_expression AS st
                ON t.target_id = st.target_id
            LEFT JOIN brain AS b 
                ON t.target_id = b.target_id
            LEFT JOIN eye AS e 
                ON t.target_id = e.target_id
            LEFT JOIN endocrine AS en
                ON t.target_id = en.target_id
            LEFT JOIN respiratory AS r 
                ON t.target_id = r.target_id
            LEFT JOIN digestive AS d
                ON t.target_id = d.target_id
            LEFT JOIN gastro AS g
                ON t.target_id = g.target_id
            LEFT JOIN liv_gal AS l
                ON t.target_id = l.target_id
            LEFT JOIN pancreas AS p 
                ON t.target_id = p.target_id
            LEFT JOIN kidney_bladder AS k
                ON t.target_id = k.target_id
            LEFT JOIN male AS m
                ON t.target_id = m.target_id
            LEFT JOIN female AS f 
                ON t.target_id = f.target_id
            LEFT JOIN muscle AS mu
                ON t.target_id = mu.target_id
            LEFT JOIN soft AS s
                ON t.target_id = s.target_id
            LEFT JOIN skin AS sk
                ON t.target_id = sk.target_id
            LEFT JOIN bone_lymph AS bl
                ON t.target_id = bl.target_id
            LEFT JOIN kidney_value AS kv
                ON t.target_id = kv.target_id
            LEFT JOIN liver_value AS lv
                ON t.target_id = lv.target_id
            LEFT JOIN heart_value AS hv
                ON t.target_id = hv.target_id
            """
        )
        tissue_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, tissue_data, on = 'target_id', how='left')
        print(self.df)
    def get_isoform_exp_info(self, cursor):
        """
        Function to get data from isoform_expression table in Postgres

        Mininum and maximum expression from all the isoforms for a target is recorded here for each 
        of the regions in the isoform_expression table

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                SELECT 
                    target_id,
                    COUNT(*) AS num_transcript_isoforms,
                    MAX(brain_cerebellum) AS max_brain_cerebellum_exp,
                    MAX(brain_cerebellar_hemisphere) AS max_brain_cerebellar_hemisphere_exp,
                    MAX(brain_hypothalamus) AS max_brain_hypothalamus_exp,
                    MAX(brain_caudate) AS max_brain_caudate_exp,
                    MAX(brain_amyglada) AS max_brain_amygdala_exp,
                    MAX(brain_spinal) AS max_brain_spinal_exp,
                    MAX(brain_putamen) AS max_brain_putamen_exp,
                    MAX(brain_substantia_nigra) AS max_brain_substantia_nigra_exp,
                    MAX(brain_ba24) AS max_brain_ba24_exp,
                    MAX(brain_ba9) AS max_brain_ba9_exp,
                    MAX(brain_cortex) AS max_brain_cortex_exp,
                    MAX(heart_left_ventricle) AS max_heart_left_ventricle_exp,
                    MAX(heart_atrial_appendage) AS max_heart_atrial_appendage_exp,
                    MAX(kidney_medulla) AS max_kidney_medullar_exp,
                    MAX(kidney_cortex) AS max_kidney_cortex_exp,
                    MAX(liver) AS max_liver_exp,
                    MIN(NULLIF(brain_cerebellum,0)) AS min_brain_cerebellum_exp,
                    MIN(NULLIF(brain_cerebellar_hemisphere, 0)) AS min_brain_cerebellar_hemisphere_exp,
                    MIN(NULLIF(brain_hypothalamus, 0)) AS min_brain_hypothalamus_exp,
                    MIN(NULLIF(brain_caudate, 0)) AS min_brain_caudate_exp,
                    MIN(NULLIF(brain_amyglada, 0)) AS min_brain_amygdala_exp,
                    MIN(NULLIF(brain_spinal, 0)) AS min_brain_spinal_exp,
                    MIN(NULLIF(brain_putamen, 0)) AS min_brain_putamen_exp,
                    MIN(NULLIF(brain_substantia_nigra, 0)) AS min_brain_substantia_nigra_exp,
                    MIN(NULLIF(brain_ba24, 0)) AS min_brain_ba24_exp,
                    MIN(NULLIF(brain_ba9, 0)) AS min_brain_ba9_exp,
                    MIN(NULLIF(brain_cortex, 0)) AS min_brain_cortex_exp,
                    MIN(NULLIF(heart_left_ventricle, 0)) AS min_heart_left_ventricle_exp,
                    MIN(NULLIF(heart_atrial_appendage, 0)) AS min_heart_atrial_appendage_exp,
                    MIN(NULLIF(kidney_medulla, 0)) AS min_kidney_medulla_exp,
                    MIN(NULLIF(kidney_cortex, 0)) AS min_kidney_cortex_exp,
                    MIN(NULLIF(liver, 0)) AS min_liver_exp
                FROM isoform_expression
                GROUP BY target_id
            """
        )
        isoform_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, isoform_data, on = 'target_id', how='left')
        print(self.df)
    def get_drug_interaction_info(self, cursor):
        """
        Function to get data from drug_interaction table in Postgres

        Total number of drug-target interactions as well as the highest interaction score and name of the drug with
        this highest interaction score

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                WITH ranked_int AS (
                    SELECT target_id, interaction_score, drug_name, ROW_NUMBER() OVER(PARTITION BY target_id ORDER BY interaction_score DESC) AS rn
                    FROM drug_interaction
                ),

                num AS (
                    SELECT target_id, COUNT(DISTINCT drug_name) AS num_drug_interactions
                    FROM drug_interaction
                    GROUP BY target_id
                )

                SELECT n.target_id, n.num_drug_interactions, ROUND(r.interaction_score::numeric, 3) AS max_drug_interaction_score, r.drug_name AS max_interaction_drug_name
                FROM num AS n
                LEFT JOIN ranked_int AS r
                    ON n.target_id = r.target_id
                WHERE rn = 1
            """
        )
        drug_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, drug_data, on = 'target_id', how='left')
        print(self.df)
    def get_pdb_info(self, cursor):

        """
        Function to get data from the pdb_structure and domain_drugebility tables in Postgres

        Total number of sites in domain_drugebility where the site is tractable, and where the site is druggable. 
        These are calculated independently. The total number of pdb sites is also recorded. The proportion of sequence
        and domains covered is also recorded.

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """

        cursor.execute(
            """
                WITH pdb AS (
                    SELECT target_id, COUNT(*) as pdb_total_count
                    FROM pdb_structure
                    GROUP BY target_id
                ),

                tractable AS (
                    SELECT target_id, COUNT(*) as pdb_sites_tractable
                    FROM domain_drugebility
                    WHERE tractable = 1
                    GROUP BY target_id
                ),

                druggable AS (
                    SELECT target_id, COUNT(*) AS pdb_sites_druggable
                    FROM domain_drugebility
                    WHERE druggable = 1
                    GROUP BY target_id
                )

                SELECT p.target_id, p.pdb_total_count, t.pdb_sites_tractable, d.pdb_sites_druggable
                FROM pdb AS p
                LEFT JOIN tractable AS t
                    ON p.target_id = t.target_id
                LEFT JOIN druggable AS d
                    ON p.target_id = d.target_id
            """
        )
        pdb_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        cursor.execute(
            """
                SELECT target_id, MIN(CAST(start AS numeric)) AS range_start, MAX(CAST(stop as numeric)) AS range_stop
                FROM pdb_structure, UNNEST(string_to_array(start_pos, ',')) AS start, UNNEST(string_to_array(stop_pos, ',')) AS stop
                WHERE CAST(start as numeric) > 0 
                GROUP BY target_id
            """
        )
        
        pdb_coverage = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        cursor.execute(
            """
                SELECT target_id, length, domain_positions FROM uniprot
            """
        )

        uniprot_domain = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        targets = []
        domain_covered = []
        n_length = []
        sequence_covered = []
        for tid in self.df['target_id']:
            n_residues = 0
            domain_coverages = []
            if tid in pdb_coverage['target_id'].tolist():
                curr_pdb_coverage = pdb_coverage[pdb_coverage['target_id'] == tid]
                start = int(curr_pdb_coverage.range_start.tolist()[0])
                stop = int(curr_pdb_coverage.range_stop.tolist()[0])
                if tid not in uniprot_domain['target_id'].tolist():
                    continue
                curr_uniprot_domain = uniprot_domain[uniprot_domain['target_id'] == tid]
                if start > curr_uniprot_domain.length.tolist()[0]:
                    continue
                n_residues += (stop - start + 1)
                domain_positions = curr_uniprot_domain.domain_positions.to_list()[0]
                domain_range = range_list(domain_positions)
                for j in domain_range:
                    d_range = range(j[0], j[1] + 1)
                    p_range = range(start, stop + 1)
                    overlap = len(set(d_range).intersection(p_range)) / len(d_range)
                    domain_coverages.append(overlap)
                if not domain_range:
                    curr_domain_covered = np.nan
                else:
                    curr_domain_covered = sum(domain_coverages) / len(domain_range)
                curr_n_length = n_residues
                curr_sequence_covered = (
                                            1 if (n_residues / curr_uniprot_domain.length.tolist()[0]) > 1
                                            else n_residues / curr_uniprot_domain.length.tolist()[0]
                                        )

                targets.append(tid)
                domain_covered.append(curr_domain_covered)
                n_length.append(curr_n_length)
                sequence_covered.append(curr_sequence_covered)
        
        coverage_info = pd.DataFrame({'target_id': targets,
                                        'proportion_domain_covered': domain_covered,
                                        'proportion_sequence_covered': sequence_covered})
        self.df = pd.merge(self.df, pdb_data, on = 'target_id', how='left')
        self.df = pd.merge(self.df, coverage_info, on = 'target_id', how = 'left')
        print(self.df)
    def get_alphafold_info(self, cursor):
        """
        Function to get data from structure_prediction table in Postgres

        Total sequence length predicted by AlphaFold, number of predicted models within AlphaFold
        for the target, and mean plddt score

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                SELECT 
                    target_id,
                    SUM(sequence_length) AS alphafold_sequence_length, 
                    COUNT(*) AS num_alphafold_predictions, 
                    ROUND(CAST(AVG(mean_plddt_score) AS numeric), 3) AS mean_plddt_score
                FROM structure_prediction
                GROUP BY target_id
            """
        )
        alphafold_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, alphafold_data, on = 'target_id', how='left')
        print(self.df)
    def get_pocket_info(self, cursor):
        """
        Function to get data from pocket_druggability table in Postgres

        Average values for druggability score, score, total SASA, volume and fraction apolar as well
        as standard deviation of the druggability score accross all pockets. We also the total number of 
        druggable pockets (with a druggability score > 0.5) as well as the total number of distinct
        PDBs with a druggable pocket as well

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                with avgs AS (
                    SELECT 
                        target_id, 
                        AVG(druggability_score) AS avg_druggability_score,
                        stddev(druggability_score) AS stddev_druggability_score,
                        AVG(score) AS avg_pocket_score,
                        AVG(total_sasa) AS avg_area,
                        AVG(volume) AS avg_volume, 
                        AVG((apolar_sasa/NULLIF(total_sasa, 0)) * 100) AS avg_fraction_apolar
                    FROM pocket_druggability
                    GROUP BY target_id
                ),
                total AS (
                    SELECT target_id, COUNT(*) AS total_druggable_pockets
                    FROM pocket_druggability
                    WHERE druggability_score > 0.5
                    GROUP BY target_id
                ),
                pdbs AS (
                    SELECT 
                        target_id,
                        COUNT(DISTINCT pdb_id) AS pdbs_with_druggable_pockets
                    FROM pocket_druggability
                    WHERE druggability_score > 0.5
                    GROUP BY target_id
                )

                SELECT 
                    a.target_id, 
                    avg_druggability_score, 
                    stddev_druggability_score,
                    avg_pocket_score,
                    avg_area,
                    avg_volume,
                    avg_fraction_apolar,
                    t.total_druggable_pockets,
                    p.pdbs_with_druggable_pockets
                FROM avgs AS a
                LEFT JOIN total AS t
                    ON a.target_id = t.target_id
                LEFT JOIN pdbs AS p
                    ON a.target_id = p.target_id
            """
        )
        pocket_data = pd.DataFrame(cursor.fetchall(), columns= [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, pocket_data, on = 'target_id', how='left')
        print(self.df)
    def get_chemical_probe_info(self, cursor):
        """
        Function to get data from chemical_probe table in Postgres

        Total number of chemical probes recorded for a target

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """

        cursor.execute(
            """
                SELECT target_id, COUNT(*) AS chemical_probe_count
                FROM chemical_probe
                GROUP BY target_id
            """
        )

        probe_info = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, probe_info, on = 'target_id', how='left')
        print(self.df)
    def get_biomarker_info(self, cursor):
        """
        Function to get data from biomarker table in Postgres

        Total number of records for target being used as a biomarker, along with all the different
        types of biomarkers the target has been used as, as well as the disease context for them.

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                SELECT 
                    target_id, 
                    COUNT(*) AS target_as_biomarker_count,
                    STRING_AGG(DISTINCT biomarker_type, ', ') AS target_as_biomarker_types,
                    STRING_AGG(DISTINCT disease_name, ', ') AS biomarker_diseases
                FROM biomarker
                GROUP BY target_id
            """
        )
        biomarker_info = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, biomarker_info, on = 'target_id', how='left')
        print(self.df)
    def get_celline_info(self, cursor):
        """
        Function to get data from hpa_celline table in Postgres

        Cell line with maximum expression and disease subtype in the context of samples taken
        from central nervous system as well as cell line with maximum expression and its disease
        subtype for all cell lines recorded

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                WITH ranked_cns AS (
                    SELECT 
                        target_id,
                        cell_line AS max_cns_expression_cell_line,
                        disease_subtype AS max_cns_expression_disease_subtype,
                        ntpm AS max_cns_expression_ntpm,
                        ROW_NUMBER() OVER(PARTITION by target_id ORDER BY ntpm DESC) AS rn_cns
                    FROM hpa_celline
                    WHERE sample_collection_site IN ('Central nervous system', 'Central_nervous_system')
                ),

                ranked_all AS(
                SELECT 
                    target_id,
                    cell_line AS max_expression_cell_line,
                    ntpm AS max_expression_ntpm,
                    primary_disease AS max_expression_primary_disease,
                    disease_subtype AS max_expression_disease_subtype,
                    sample_collection_site AS max_expression_sample_collection_site,
                    ROW_NUMBER() OVER(PARTITION by target_id ORDER BY ntpm DESC) AS rn_all
                FROM hpa_celline
                )

                SELECT 
                    ra.target_id,
                    max_expression_cell_line,
                    max_expression_ntpm,
                    max_expression_primary_disease,
                    max_expression_sample_collection_site,
                    max_cns_expression_cell_line,
                    max_cns_expression_ntpm
                FROM ranked_cns AS r
                FULL OUTER JOIN ranked_all AS ra
                    ON r.target_id = ra.target_id
                WHERE rn_cns = 1 AND rn_all = 1;
            """
        )
        celline_info = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, celline_info, on = 'target_id', how='left')
        print(self.df)
    def get_bindindb_info(self, cursor):
        """
        Function to get data from bindingdb_bioactivity table in Postgres

        Total number of bindingdb biaoctives with a recorded ki, ic50, ec50, and/or kd,
        total number of potent bioactives (defined as having ic50, ec50, kd, or ki value <= 100), and total number 
        of potent bioactives that also have a phase in drug discovery cycle as 2 or higher

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """

        cursor.execute(
            """
                WITH bindingdb AS (
                    SELECT b.target_id, b.bindingdb_ligand_name, ki, ic50, ec50, kd, cp.max_phase
                    FROM bindingdb_bioactivity as b
                    LEFT JOIN chembl_compound_property AS cp
                        ON b.chembl_id = cp.chembl_id
                ),
                
                count AS (
                    SELECT target_id, COUNT(DISTINCT bindingdb_ligand_name) AS bindingDB_count
                    FROM bindingdb_bioactivity
                    GROUP BY target_id
                ),

                dat AS (
                    SELECT target_id, bindingdb_ligand_name, max_phase,
                        CASE
                            WHEN ic50 IS NOT NULL THEN
                            NULLIF(REGEXP_REPLACE(ic50, '^[^\d-]*', '', 'g'), '')::float
                        ELSE NULL
                        END AS ic50,
                        CASE
                            WHEN ec50 IS NOT NULL THEN
                            NULLIF(REGEXP_REPLACE(ic50, '^[^\d-]*', '', 'g'), '')::float
                        ELSE NULL
                        END AS ec50,
                        CASE
                            WHEN ki IS NOT NULL THEN
                            NULLIF(REGEXP_REPLACE(ic50, '^[^\d-]*', '', 'g'), '')::float
                        ELSE NULL
                        END AS ki,
                        CASE
                            WHEN kd IS NOT NULL THEN
                            NULLIF(REGEXP_REPLACE(ic50, '^[^\d-]*', '', 'g'), '')::float
                        ELSE NULL
                        END AS kd
                    FROM bindingdb
                ),

                potent AS (
                    SELECT target_id, COUNT(DISTINCT bindingdb_ligand_name) AS bindingdb_potent_count
                    FROM dat
                    WHERE ic50 <= 100 OR ec50 <= 100 OR ki <= 100 OR kd <= 100
                    GROUP BY target_id
                ),

                potent_max_phase AS (
                    SELECT target_id, COUNT(DISTINCT bindingdb_ligand_name) AS bindingdb_potent_phase2_count
                    FROM dat
                    WHERE (ic50 <= 100 OR ec50 <= 100 OR ki <= 100 OR kd <= 100) AND max_phase >= 2
                    GROUP BY target_id
                )

                SELECT c.target_id, c.bindingDB_count, p.bindingdb_potent_count, pm.bindingdb_potent_phase2_count
                FROM count AS c
                LEFT JOIN potent AS p
                    ON c.target_id = p.target_id
                LEFT JOIN potent_max_phase AS pm
                    ON c.target_id = pm.target_id
            """
        )
        bindingdb_info = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, bindingdb_info, on = 'target_id', how='left')
        print(self.df)
    def get_chembl_info(self, cursor):
        """
        Function to get data from chembl_bioactivity table in Postgres

        Average value and standard deviation of value for bioactives in chembl, total number
        of bioactives with moderate, good, and great selectivity

        Args
        -----
        cursor: psycopg2.extensions.cursor
            A standard psycopg2 cursor object used to execute SQL queries and fetch results.
        """
        cursor.execute(
            """
                SELECT
                    chembl_id,
                    target_chembl_id,
                    ROUND(AVG(standard_value)::numeric, 2) AS avg_value,
                    ROUND(STDDEV(standard_value)::numeric, 2) AS sttdev,
                    COUNT(*) AS n_values
                FROM chembl_bioactivity
                WHERE pchembl_value >= 8 
                    AND standard_type IN ('Ki', 'Kd')
                    AND standard_relation = '='
                GROUP BY target_chembl_id, chembl_id
            """
        )
        binding_data = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        cursor.execute(
            """
                SELECT * 
                FROM chembl_bioactivity 
                WHERE pchembl_value >= 8 
                    AND standard_type IN ('Ki', 'Kd')
            """
        )
        best = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        entropies = []
        if not binding_data.empty:
            for name, group in binding_data.groupby('chembl_id'):
                group = group[(group['sttdev'] < group['avg_value'])].copy()
                if group.empty:
                    continue
                group['association'] = (1 / group.avg_value)
                group['association_prob'] = (group.association / group.association.sum()).astype(float)
                best_target_id = group.loc[group['association_prob'].idxmax()]['target_chembl_id']
                entropies.append({'Selectivity': round(sc.entropy(group.association_prob), 2), 'chembl_id': name,
                                  'number of other targets': len(group),
                                  'best_target_id': best_target_id})

            entropy = pd.DataFrame(data=entropies)

            if not entropy.empty:
                best = pd.merge(best, entropy, on='chembl_id')
            else:
                best['Selectivity'] = np.nan
                best['lig_id'] = np.nan
                best['number of other targets'] = np.nan
                best['targets name'] = np.nan
                best['best_target_id'] = np.nan


            total_moderate_selectivity = best[
                (best['Selectivity'] <= 2) & (best['best_target_id'] == best['target_chembl_id']) & (
                        best['number of other targets'] > 1)].groupby(
                'target_id')['chembl_id'].nunique().reset_index().rename(
                columns={'chembl_id': 'chembl_bioactives_moderate_selectivity_count'})
            total_good_selectivity = \
                best[(best['Selectivity'] <= 1.5) & (best['best_target_id'] == best['target_chembl_id']) & (
                        best['number of other targets'] > 1)].groupby('target_id')[
                    'chembl_id'].nunique().reset_index().rename(
                    columns={'chembl_id': 'chembl_bioactives_good_selectivity_count'})
            total_great_selectivity = best[
                (best['Selectivity'] <= 1) & (best['best_target_id'] == best['target_chembl_id']) & (
                        best['number of other targets'] > 1)].groupby(
                'target_id')['chembl_id'].nunique().reset_index().rename(
                columns={'chembl_id': 'chembl_bioactives_great_selectivity_count'})
        else:
            total_moderate_selectivity = pd.DataFrame({'target_id': [], 'ChEMBL_bioactives_moderate_selectivity_count': []})
            total_good_selectivity = pd.DataFrame({'target_id': [], 'ChEMBL_bioactives_good_selectivity_count': []})
            total_great_selectivity = pd.DataFrame({'target_id': [], 'ChEMBL_bioactives_great_selectivity_count': []})
        
        cursor.execute (
            """
                WITH total_bioac AS (
                    SELECT target_id, COUNT(DISTINCT chembl_id) AS chembl_total_count
                    FROM chembl_bioactivity
                    GROUP BY target_id
                ),

                total_potent AS (
                    SELECT target_id, COUNT(DISTINCT chembl_id) AS chembl_potent_count
                    FROM chembl_bioactivity
                    WHERE pchembl_value >= 8
                    GROUP BY target_id
                )

                SELECT b.target_id, b.chembl_total_count, p.chembl_potent_count
                FROM total_bioac AS b
                LEFT JOIN total_potent AS p
                    ON b.target_id = p.target_id
            """
        )
        count_data = pd.DataFrame(cursor.fetchall(), columns = [i[0] for i in cursor.description])
        self.df = pd.merge(self.df, count_data, on = 'target_id', how='left')
        self.df = pd.merge(self.df, total_moderate_selectivity, on = 'target_id', how='left')
        self.df = pd.merge(self.df, total_good_selectivity, on = 'target_id', how='left')
        self.df = pd.merge(self.df, total_great_selectivity, on = 'target_id', how='left')
        print(self.df)
        


    
