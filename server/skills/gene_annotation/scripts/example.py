"""gene_annotation — OmicVerse tutorial reference."""
import json, omicverse as ov
genes = ['ACE2', 'TMPRSS2', 'VWF']
result = ov.biocontext.query(genes=genes, species='Human', sources=['UniProt', 'GO'])
print(json.dumps({'genes': genes, 'n_annotations': len(result)}))
