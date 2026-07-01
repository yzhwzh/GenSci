import { useState, useEffect } from 'react'
import { Loader2, Sparkles, Search, BarChart3, Table2, Network, ArrowLeftRight, Activity, Circle, ScatterChart, Box, FileText, BarChart2, Maximize2, Minimize2, BookOpen } from 'lucide-react'
import { fetchSkills } from '../../api/analysis'
import type { SkillDef } from '../../api/types'

// Example prompts for each skill
const EXAMPLES: Record<string, string[]> = {
  get_data_summary: ['Summarize this dataset', 'How many cells and genes?', 'What cell types are present?'],
  expression_plot: ['Show ACE2 expression by CellType and Group', 'ACE2 expression ratio per sample per cell type grouped by Group', 'Per-sample boxplot of ACE2', 'Aggregate barplot of VWF by Group'],
  find_marker_genes: ['Find markers for each cell type', 'Top markers for Epithelial cells', 'Find cell-type-specific markers using COSG'],
  differential_expression: ['DEG between two groups', 'Find upregulated genes in Disease vs Control', 'Differential expression analysis'],
  find_related_genes: ['Genes co-expressed with ACE2', 'Correlated with VWF', 'Find genes like CD79A'],
  co_expression: ['Co-expression of EGFR, PD1, PSMA', 'Venn of ACE2, TMPRSS2', 'UpSet of 4+ genes'],
  gene_info: ['What does ACE2 do?', 'Function of TMPRSS2, VWF', 'Pathways for TP53'],
  aucell_pathway_scoring: ['Score apoptosis pathway activity', 'Compute AUCell for TNF signaling', 'Pathway activity of cell cycle genes'],
  cell_communication: ['Run cell communication analysis', 'Find ligand-receptor pairs', 'CellPhoneDB analysis'],
  pathway_enrichment: ['GO enrichment for my DEG list', 'KEGG pathway analysis', 'Find enriched pathways for my genes'],
  gene_regulatory_network: ['Run SCENIC GRN analysis', 'Find master regulators', 'TF regulon activity'],
  gene_annotation: ['Annotate ACE2, TMPRSS2', 'Query protein function for VWF', 'Find pathways for my gene list'],
  cell_type_proportions_dct: ['Compare cell type abundance between groups', 'DCT analysis Disease vs Control', 'Which cells change in proportion?'],
  trajectory_inference: ['PAGA trajectory analysis', 'Palantir pseudotime inference', 'RNA velocity with scVelo'],
  subcluster_annotation: ['Sub-cluster Epithelial cells', 'Subpopulations in T cells', 'Re-cluster Macrophages at resolution 0.8'],
  perturbation_analysis: ['Simulate ACE2 knockout', 'TP53 overexpression effects', 'MYC perturbation analysis'],
  cell_fate_analysis: ['Find fate-driving genes', 'Cell fate analysis along pseudotime', 'Identify lineage-specific genes'],
  multiomics_integration: ['SIMBA batch integration', 'Integrate multiple samples', 'Multi-omics data integration'],
  statistical_analysis: ['t-test between groups for nFeature_RNA', 'Mann-Whitney U test', 'Gene expression stats for ACE2'],
  foundation_model: ['Run Geneformer embeddings', 'scGPT cell embedding', 'UCE cross-species integration'],
  execute_python: ['Run custom Python code', 'Execute multi-step analysis', 'Reproduce a tutorial result'],
  custom_visualization: ['UMAP colored by CellType', 'Violin plot of ACE2 by Group', 'Dotplot of marker genes'],
  export_tables: ['Export cell type counts', 'Export obs metadata', 'Export ACE2 expression values'],
  protein_interaction: ['STRING PPI for ACE2, TMPRSS2', 'Find interaction partners for VWF', 'PPI network of my DEG list'],
}

const ICON_MAP: Record<string, typeof Sparkles> = {
  get_data_summary: Search, expression_plot: BarChart3, co_expression: Activity, gene_info: FileText, execute_python: Sparkles,
  find_marker_genes: Table2, differential_expression: ArrowLeftRight, find_related_genes: Network,
  aucell_pathway_scoring: Activity, cell_communication: Circle, pathway_enrichment: BarChart2,
  gene_regulatory_network: ScatterChart, gene_annotation: FileText, cell_type_proportions_dct: Box,
  trajectory_inference: ScatterChart, subcluster_annotation: Table2, perturbation_analysis: Activity,
  statistical_analysis: BarChart2, foundation_model: Sparkles, custom_visualization: BarChart3,
  export_tables: FileText, protein_interaction: Network, cell_fate_analysis: Activity,
  multiomics_integration: Circle, differential_expression: ArrowLeftRight, single_annotation: BookOpen,
}

const SUGGESTIONS: Record<string, string[]> = {
  single_annotation: ['Annotate cell types', 'Find markers for each cluster', 'Transfer labels from reference'],
  foundation_model: ['Generate scGPT embeddings', 'Run Geneformer', 'UCE cross-species annotation'],
  differential_expression: ['DEG between two groups', 'Disease vs Control comparison', 'Find upregulated genes'],
}

export default function SkillCards({ onSelectExample }: { onSelectExample?: (text: string) => void }) {
  const [skills, setSkills] = useState<(SkillDef & { has_tool?: boolean; has_skill_md?: boolean })[]>([])
  const [loading, setLoading] = useState(true)
  const [expandedId, setExpandedId] = useState<string | null>(null)

  useEffect(() => {
    fetchSkills()
      .then(setSkills)
      .catch(() => setSkills([]))
      .finally(() => setLoading(false))
  }, [])

  const CATEGORIES: Record<string, { label: string; icon: typeof Sparkles; color: string; skillNames: string[] }> = {
    core: { label: 'Core Analysis', icon: Sparkles, color: 'blue', skillNames: ['get_data_summary', 'expression_plot', 'find_marker_genes', 'find_related_genes', 'co_expression', 'gene_info'] },
    utility: { label: 'Utility Tools', icon: BarChart2, color: 'teal', skillNames: ['statistical_analysis', 'export_tables'] },
    execute: { label: 'Code Execution', icon: Sparkles, color: 'green', skillNames: ['execute_python'] },
  }

  if (loading) return <div className="flex items-center justify-center py-12"><Loader2 className="w-5 h-5 text-blue-400 animate-spin" /></div>
  if (skills.length === 0) return null

  const docOnly = skills.filter(s => !s.has_tool && s.has_skill_md)
  const withTool = skills.filter(s => s.has_tool)

  return (
    <div className="space-y-5">
      {/* Categorized tool skills */}
      {Object.entries(CATEGORIES).map(([key, cat]) => {
        const catSkills = cat.skillNames.map(n => withTool.find(s => s.name === n)).filter(Boolean) as typeof withTool
        if (catSkills.length === 0) return null
        return (
          <div key={key}>
            <div className="flex items-center gap-2 mb-2.5">
              <cat.icon className={`w-3.5 h-3.5 text-${cat.color}-500`} />
              <span className="text-[11px] font-semibold text-gray-600">{cat.label}</span>
              <span className="text-[9px] text-gray-400 bg-gray-100 px-1.5 py-0.5 rounded">{catSkills.length}</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {catSkills.map(s => <Card key={s.name} skill={s} expanded={expandedId === s.name} onToggle={() => setExpandedId(expandedId === s.name ? null : s.name)} onSelectExample={onSelectExample} />)}
            </div>
          </div>
        )
      })}

      {/* Reference skills */}
      {docOnly.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-2.5">
            <BookOpen className="w-3.5 h-3.5 text-amber-500" />
            <span className="text-[11px] font-semibold text-gray-600">Reference Skills</span>
            <span className="text-[9px] text-gray-400 bg-gray-100 px-1.5 py-0.5 rounded">{docOnly.length}</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {[...docOnly].sort((a, b) => a.name === 'differential_expression' ? -1 : b.name === 'differential_expression' ? 1 : 0).map(s => <DocCard key={s.name} skill={s} onSelectExample={onSelectExample} />)}
          </div>
        </div>
      )}
    </div>
  )
}

function Card({ skill, expanded, onToggle, onSelectExample }: {
  skill: SkillDef & { has_tool?: boolean }; expanded: boolean; onToggle: () => void; onSelectExample?: (text: string) => void
}) {
  const Icon = ICON_MAP[skill.name] || Sparkles
  const examples = EXAMPLES[skill.name] || []
  const allParams = skill.parameters?.required ?? []
  const optParams = Object.keys(skill.parameters?.properties ?? {}).filter(k => !(skill.parameters?.required ?? []).includes(k))

  return (
    <article className={`bg-white border rounded-xl overflow-hidden hover:border-blue-300 hover:shadow-sm transition-all flex flex-col ${expanded ? 'border-blue-300 shadow-sm md:col-span-2' : 'border-gray-200'}`}>
      <button onClick={onToggle} className="flex items-start gap-2.5 px-3 pt-3 pb-1 text-left w-full hover:bg-gray-50/50 transition-colors">
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-50 to-indigo-50 flex items-center justify-center shrink-0 mt-0.5 ring-1 ring-blue-100/50">
          <Icon className="w-3.5 h-3.5 text-blue-500" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3 className="text-[12px] font-semibold text-gray-800">{skill.name.replace(/_/g, ' ')}</h3>
            {skill.has_tool && <span className="text-[9px] text-green-600 bg-green-50 px-1.5 py-0.5 rounded border border-green-200">tool</span>}
          </div>
          <div className="text-[9px] text-gray-400 font-mono mt-0.5">{skill.name}</div>
        </div>
        <div className="text-gray-300 shrink-0 mt-1">{expanded ? <Minimize2 className="w-3 h-3" /> : <Maximize2 className="w-3 h-3" />}</div>
      </button>

      {!expanded ? (
        <>
          <p className="text-[10px] text-gray-500 leading-relaxed px-3 py-1">{skill.description.slice(0, 120)}...</p>
          <div className="flex flex-wrap gap-1 px-3 pb-1 mt-auto">
            {allParams.slice(0, 2).map(p => <span key={p} className="text-[9px] bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded">{p}</span>)}
            <span className="text-[9px] text-gray-400 px-1 py-0.5">{allParams.length + optParams.length} params</span>
          </div>
          {/* Example chips in collapsed view */}
          {examples.length > 0 && (
            <div className="flex flex-wrap gap-1 px-3 pb-2">
              {examples.slice(0, 2).map((ex, i) => (
                <button key={i} onClick={(e) => { e.stopPropagation(); onSelectExample?.(ex) }}
                  className="text-[9px] bg-gray-50 text-gray-400 hover:text-blue-500 hover:bg-blue-50 px-1.5 py-0.5 rounded transition-colors truncate max-w-[140px]">
                  💡 {ex}
                </button>
              ))}
            </div>
          )}
        </>
      ) : (
        <div className="px-3 pb-3 space-y-2">
          <p className="text-[10px] text-gray-500 leading-relaxed">{skill.description}</p>
          {allParams.length + optParams.length > 0 && (
            <div>
              <div className="text-[9px] text-gray-400 font-medium mb-1">parameters</div>
              <div className="flex flex-wrap gap-1">
                {allParams.map(p => <span key={p} className="text-[9px] bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded border border-blue-100">{p} (required)</span>)}
                {optParams.map(p => <span key={p} className="text-[9px] bg-gray-50 text-gray-500 px-1.5 py-0.5 rounded border border-gray-100">{p}</span>)}
              </div>
            </div>
          )}
          {/* Examples in expanded view */}
          {examples.length > 0 && (
            <div>
              <div className="text-[9px] text-gray-400 font-medium mb-1">example prompts</div>
              <div className="space-y-0.5">
                {examples.map((ex, i) => (
                  <button key={i} onClick={() => onSelectExample?.(ex)}
                    className="w-full text-left text-[10px] text-gray-500 hover:text-blue-600 hover:bg-blue-50 px-1.5 py-0.5 rounded transition-colors block">
                    💡 {ex}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </article>
  )
}

function DocCard({ skill, onSelectExample }: { skill: SkillDef & { has_skill_md?: boolean }; onSelectExample?: (text: string) => void }) {
  const Icon = ICON_MAP[skill.name] || BookOpen
  const examples = SUGGESTIONS[skill.name] || [`Use ${skill.name}`]

  return (
    <article className="bg-white border border-amber-200 rounded-xl overflow-hidden hover:border-amber-300 hover:shadow-sm transition-all flex flex-col">
      <div className="flex items-start gap-2.5 px-3 pt-3 pb-1">
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-amber-50 to-orange-50 flex items-center justify-center shrink-0 mt-0.5 ring-1 ring-amber-100/50">
          <Icon className="w-3.5 h-3.5 text-amber-500" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3 className="text-[12px] font-semibold text-gray-800">{skill.name.replace(/_/g, ' ')}</h3>
            <span className="text-[9px] text-amber-600 bg-amber-50 px-1.5 py-0.5 rounded border border-amber-200">reference</span>
          </div>
          <div className="text-[9px] text-gray-400 font-mono mt-0.5">{skill.name}</div>
        </div>
      </div>
      <p className="text-[10px] text-gray-500 leading-relaxed px-3 py-1">{skill.description}</p>
      <div className="mx-3 mb-2 px-2 py-1.5 bg-amber-50 rounded-lg border border-amber-100">
        <div className="text-[9px] text-amber-500 font-medium mb-1">example prompts</div>
        {examples.map((ex, i) => (
          <button key={i} onClick={() => onSelectExample?.(ex)}
            className="w-full text-left text-[10px] text-gray-500 hover:text-amber-600 hover:bg-amber-100 px-1.5 py-0.5 rounded transition-colors block truncate">
            💡 {ex}
          </button>
        ))}
      </div>
    </article>
  )
}
