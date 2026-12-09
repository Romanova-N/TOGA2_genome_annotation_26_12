# Plotting functions, shared colors and style for all R notebooks.
# Colors must match src/plotting.py.

# Same species/condition = same color in every figure (colorblind-friendly).
species_colors <- c(
  # species_a = "#0072B2",
  # species_b = "#E69F00"
)

# Okabe-Ito palette and category colors: same values as src/plotting.py.
okabe_ito <- c("#0072B2", "#56B4E9", "#E69F00", "#D55E00", "#009E73", "#F0E442", "#CC79A7", "#999999")
busco_colors <- c(busco_S = "#0072B2", busco_D = "#56B4E9", busco_F = "#E69F00", busco_M = "#D55E00")
omark_completeness_colors <- c(omark_single = "#0072B2", omark_duplicated = "#56B4E9", omark_missing = "#D55E00")
omark_consistency_colors <- c(omark_consistent = "#009E73", omark_inconsistent = "#E69F00",
                              omark_contaminant = "#D55E00", omark_unknown = "#999999")
toga2_class_colors <- c(toga2_FI = "#0072B2", toga2_I = "#56B4E9", toga2_PI = "#009E73", toga2_UL = "#E69F00",
                        toga2_L = "#D55E00", toga2_M = "#999999")
reference_support_colors <- c(both = "#009E73", csia_Csi_T2T_1.0 = "#0072B2", amis_rAllMis1 = "#CC79A7")
