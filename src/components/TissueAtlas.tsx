import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { fetchDatasets } from '../api/datasets'
import { ORGAN_SHAPES } from '../data/mockData'
import type { DatasetInfo } from '../api/types'

interface TissueDiseaseMap {
  [tissue: string]: { name: string; count: number }[]
}

const SHAPE_MAP = Object.fromEntries(ORGAN_SHAPES.map((o) => [o.slug, o]))

const MOUSE_SILHOUETTE = 'M350,200 C350,180 380,160 420,160 C460,160 490,180 490,200 C500,210 510,225 505,240 C510,250 530,260 540,280 C550,300 555,320 550,340 C555,360 560,400 555,430 C550,460 540,480 530,500 C535,520 540,550 535,580 C530,610 520,630 510,650 C505,670 500,690 495,710 C490,730 488,750 490,770 C485,790 480,810 478,830 C475,850 475,870 478,890 C480,910 485,930 490,950 C495,970 500,990 498,1010 C496,1030 490,1050 480,1070 C475,1085 468,1100 460,1120 L450,1140 C445,1155 440,1170 435,1185 C430,1200 425,1215 418,1230 C412,1245 405,1260 395,1275 C388,1285 380,1295 370,1305 L360,1310 C350,1315 340,1318 330,1320 C320,1318 310,1315 300,1310 L290,1305 C280,1295 272,1285 265,1275 C255,1260 248,1245 242,1230 C235,1215 230,1200 225,1185 C220,1170 215,1155 210,1140 L200,1120 C192,1100 185,1085 180,1070 C170,1050 164,1030 162,1010 C160,990 165,970 170,950 C175,930 180,910 182,890 C185,870 185,850 182,830 C180,810 175,790 170,770 C172,750 170,730 165,710 C160,690 155,670 150,650 C140,630 130,610 125,580 C120,550 125,520 130,500 C125,480 115,460 110,430 C105,400 110,360 115,340 C110,320 115,300 125,280 C135,260 155,250 160,240 C155,225 165,210 175,200 C180,180 190,165 210,160 C240,160 270,165 300,175 C320,185 340,195 350,200 Z M240,260 C230,280 225,300 225,320 C230,340 240,350 250,345 C260,340 265,320 260,300 C255,280 245,265 240,260 Z M430,260 C440,280 445,300 445,320 C440,340 430,350 420,345 C410,340 405,320 410,300 C415,280 425,265 430,260 Z M265,360 L245,355 C240,355 235,360 238,365 L258,370 C263,370 268,365 265,360 Z M405,360 L425,355 C430,355 435,360 432,365 L412,370 C407,370 402,365 405,360 Z M295,380 L305,380 C310,380 310,385 308,388 L292,388 C290,385 290,380 295,380 Z M335,450 C300,460 270,480 250,510 C240,530 235,555 240,580 C245,600 255,615 270,620 C285,625 300,615 310,600 C320,585 325,565 325,545 C325,520 320,495 315,475 C310,460 305,455 335,450 Z M485,450 C520,460 550,480 570,510 C580,530 585,555 580,580 C575,600 565,615 550,620 C535,625 520,615 510,600 C500,585 495,565 495,545 C495,520 500,495 505,475 C510,460 515,455 485,450 Z'

const MONKEY_SILHOUETTE = 'M350,200 C360,150 420,140 470,160 C490,168 510,185 520,210 C530,235 530,260 525,280 C530,290 540,300 545,315 C550,330 550,350 545,370 C540,385 530,400 520,415 C515,430 510,445 505,460 C510,480 515,500 515,520 C515,540 510,560 505,580 C500,600 495,620 490,640 C488,660 485,680 480,700 C475,720 470,740 465,760 C458,785 450,810 440,835 C435,850 428,865 420,880 L410,900 C405,915 400,930 395,945 C390,960 385,975 380,990 C375,1005 370,1020 365,1035 C360,1050 355,1065 350,1080 L345,1090 C340,1100 335,1110 330,1120 C320,1120 310,1120 300,1120 C290,1120 280,1120 270,1120 L265,1090 C260,1080 255,1065 250,1050 C245,1035 240,1020 235,1005 C230,990 225,975 220,960 C215,945 210,930 205,915 L195,900 C185,880 178,860 172,840 C165,815 160,790 155,765 C150,745 145,725 140,705 C135,685 130,665 125,645 C120,625 115,605 115,585 C115,565 120,545 130,525 C140,505 155,490 170,480 C185,470 200,465 215,460 C230,455 245,450 255,440 C265,430 270,415 270,400 C270,385 265,370 255,360 C245,350 235,345 225,340 C215,335 210,325 210,310 C210,295 215,280 225,270 C235,260 250,255 260,250 C270,245 280,235 285,220 C290,205 295,190 300,180 C310,165 325,155 340,150 C355,145 365,155 365,170 C365,185 355,200 345,210 C335,220 320,225 310,235 C300,245 295,260 295,275 C295,290 300,305 310,315 C320,325 335,330 350,335 C365,340 380,345 390,355 C400,365 405,380 405,395 C405,410 400,425 390,435 C380,445 365,450 350,455 C335,460 320,465 310,475 C300,485 295,500 295,515 C295,530 300,545 310,555 C320,565 335,570 350,575 C365,580 380,585 390,595 C400,605 405,620 405,635 C405,650 400,665 390,675 C380,685 365,690 350,695 C335,700 320,705 310,715 C300,725 295,740 295,755 C295,770 300,785 310,795 C320,805 335,810 350,815 C365,820 380,825 390,835 C400,845 405,860 405,875 C405,890 400,905 390,915 C380,925 365,930 350,930 L300,930 C285,930 270,925 258,915 C248,905 243,890 243,875 C243,860 248,845 258,835 C268,825 283,820 300,815 C315,810 325,800 330,790 C335,780 335,770 330,765 C325,760 315,758 300,760 L250,765 C235,768 222,775 212,785 C202,795 197,810 197,825 C197,840 202,855 212,865 C222,875 235,882 250,885 C265,888 275,895 280,905 C285,915 285,928 280,940 C275,952 265,960 250,965 L210,975 C195,978 182,985 172,995 C162,1005 157,1020 157,1035 C157,1050 162,1065 172,1075 C182,1085 195,1092 210,1095 L250,1105 C265,1108 275,1115 280,1125 C285,1135 285,1148 280,1160 C275,1172 265,1180 250,1185 L210,1195 C195,1198 182,1205 172,1215 C162,1225 157,1240 157,1255 C157,1270 162,1285 172,1295 C182,1305 195,1312 210,1315 L250,1325 C265,1328 275,1335 280,1345 C285,1355 285,1368 280,1380 C275,1392 265,1400 250,1405 C235,1410 220,1412 210,1410 C200,1408 192,1402 185,1395 C178,1388 172,1380 170,1370 L155,1380 C160,1400 170,1418 185,1432 C200,1445 220,1452 240,1455 C260,1458 280,1455 300,1450 C320,1445 340,1438 355,1430 C370,1422 385,1410 395,1395 C400,1385 405,1375 405,1365 C405,1355 400,1348 390,1342 C380,1336 365,1332 350,1330 C335,1328 325,1322 320,1312 C315,1302 315,1290 320,1280 L330,1265 C340,1250 348,1235 355,1220 C362,1205 368,1190 375,1175 L385,1155 C392,1140 400,1125 410,1110 C420,1095 432,1082 445,1070 C458,1058 472,1045 485,1030 C498,1015 510,998 518,978 C526,958 530,935 530,910 C530,885 525,860 518,838 C515,828 512,818 508,808 C504,798 500,788 495,778 C485,758 478,738 472,718 C466,698 462,678 460,658 C458,638 458,618 460,598 C462,578 465,558 470,538 C475,518 480,498 485,478 C490,458 492,438 490,418 C488,398 482,380 472,365 C462,350 448,340 432,335 C416,330 400,330 388,335 C376,340 368,348 365,358 C362,368 362,378 365,385 C368,392 375,396 385,398 C395,400 408,398 420,392 C432,386 440,378 445,370 C450,362 452,355 450,350 C448,345 442,342 432,342 C422,342 408,345 395,352 C382,359 372,368 365,378 C358,388 355,398 355,408 C355,418 358,425 365,430 C372,435 382,437 395,435 C408,433 425,428 440,420 C455,412 465,402 472,390 C479,378 482,365 482,352 C482,339 478,328 470,320 C462,312 450,308 435,308 C420,308 402,312 388,320 C374,328 365,338 360,350 C355,362 353,375 355,388 C357,398 362,406 370,412 C378,418 388,420 400,418 C412,416 425,410 435,402 C442,396 447,390 450,385'

export default function TissueAtlas() {
  const navigate = useNavigate()
  const [hoveredSlug, setHoveredSlug] = useState<string | null>(null)
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 })
  const [tissueDiseases, setTissueDiseases] = useState<TissueDiseaseMap>({})
  const [species, setSpecies] = useState('Human')

  const SPECIES_LIST = ['Human', 'Mouse', 'Monkey']

  useEffect(() => {
    const loadData = () => {
      fetchDatasets()
        .then((data: DatasetInfo[]) => {
          if (!Array.isArray(data)) return
          const map: TissueDiseaseMap = {}
          for (const d of data) {
            const tissue = d.tissue?.toLowerCase() || ''
            if (!map[tissue]) map[tissue] = []
            const existing = map[tissue].find((e) => e.name === d.disease)
            if (existing) existing.count++
            else map[tissue].push({ name: d.disease, count: 1 })
          }
          setTissueDiseases(map)
        })
        .catch(() => {})
    }
    loadData()
    const interval = setInterval(loadData, 10000)
    return () => clearInterval(interval)
  }, [])

  const hovered = hoveredSlug ? SHAPE_MAP[hoveredSlug] : null
  const liveDiseases = hoveredSlug ? (tissueDiseases[hoveredSlug] ?? []) : []
  const hasData = liveDiseases.length > 0

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect()
    setMousePos({ x: e.clientX - rect.left, y: e.clientY - rect.top })
  }

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-base font-semibold text-brand-dark">
          Browse by Tissue atlas
        </h2>
        <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-0.5">
          {SPECIES_LIST.map((sp) => (
            <button
              key={sp}
              onClick={() => setSpecies(sp)}
              className={`text-[11px] font-medium px-2.5 py-1 rounded-md transition-colors ${
                species === sp
                  ? 'bg-white text-brand shadow-sm'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {sp}
            </button>
          ))}
        </div>
      </div>
      <div className="bg-white rounded-xl border border-brand-border shadow-sm p-4">
        <div className="relative flex justify-center" onMouseMove={handleMouseMove}>
          <div className="relative w-[280px] shrink-0">
            <svg viewBox="0 0 1000 1500" className="w-full h-auto block">
              {species === 'Human' ? (
                <>
                  <image
                    href="/shape-body.png"
                    x="0"
                    y="0"
                    width="750"
                    height="1509"
                    opacity="0.4"
                    preserveAspectRatio="xMinYMin meet"
                  />
                  {ORGAN_SHAPES.map((organ) => {
                    const isHovered = hoveredSlug === organ.slug
                    return (
                      <g
                        key={organ.slug}
                        className="pointer-events-auto cursor-pointer"
                        onClick={() => navigate(`/tissue/${organ.slug}`)}
                        onMouseEnter={() => setHoveredSlug(organ.slug)}
                        onMouseLeave={() => setHoveredSlug(null)}
                        role="button"
                        aria-label={`${organ.label} - click to view datasets`}
                      >
                        {organ.paths.map((d, i) => (
                          <path
                            key={`${organ.slug}-${i}`}
                            d={d}
                            fill={
                              isHovered
                                ? 'rgba(59, 68, 172, 0.25)'
                                : 'rgba(59, 68, 172, 0.04)'
                            }
                            stroke={
                              isHovered
                                ? 'rgba(59, 68, 172, 0.6)'
                                : 'rgba(59, 68, 172, 0.12)'
                            }
                            strokeWidth={isHovered ? 2.5 : 1}
                            strokeDasharray={isHovered ? '5 3' : 'none'}
                            className="transition-all duration-150 ease-in"
                          />
                        ))}
                      </g>
                    )
                  })}
                </>
              ) : species === 'Mouse' ? (
                <path
                  d={MOUSE_SILHOUETTE}
                  fill="none"
                  stroke="rgba(59, 68, 172, 0.5)"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  opacity="0.6"
                />
              ) : (
                <path
                  d={MONKEY_SILHOUETTE}
                  fill="none"
                  stroke="rgba(59, 68, 172, 0.5)"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  opacity="0.6"
                />
              )}
            </svg>

            {hovered && hoveredSlug && (
              <div
                className="absolute z-30 pointer-events-none"
                style={{
                  left: Math.min(mousePos.x + 14, 260),
                  top: Math.max(mousePos.y - 10, 0),
                }}
              >
                <div className="bg-white rounded-lg shadow-lg border border-gray-200 px-3 py-2 min-w-[160px] max-w-[220px]">
                  <div className="text-sm font-semibold text-brand-dark mb-1 flex items-center gap-1.5">
                    <span className="inline-block w-2 h-2 rounded-full bg-brand shrink-0" />
                    {hovered.label}
                  </div>
                  {hasData ? (
                    <div className="flex flex-col gap-0.5">
                      {liveDiseases.map((d) => (
                        <div key={d.name} className="flex items-center justify-between gap-2 text-xs">
                          <span className="text-brand-text-secondary truncate">{d.name}</span>
                          <span className="bg-brand-accent text-brand rounded-full px-2 py-0.5 text-[11px] font-medium leading-none whitespace-nowrap shrink-0">
                            {d.count} dataset{d.count !== 1 ? 's' : ''}
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="text-[11px] text-gray-400 italic leading-tight">
                      No datasets available yet
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="mt-2 text-center text-[10px] text-gray-400">
              Hover to highlight · Click to browse datasets
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
