"""Study 45. Physical-unit screening for the three LPDDR5X sites.
Reference volumes are not available capacity. No supplier allocation is assumed.
"""
import json
from argparse import ArgumentParser
from math import ceil, floor, isclose
if __package__:
    from . import G10_303_dram_fab as fab, G10_305_dram_upkeep as upkeep
else:
    import G10_303_dram_fab as fab, G10_305_dram_upkeep as upkeep

SITES=upkeep.SITES
# SMT2020 early HV/LM model, two streams at 5100 wafers/week per stream.
REFERENCE_WPM=2*5100*365/(7*12)
# 2025 unit sales (ASML); production (AMEC, Piotech, Skyverse, HYC).
REFERENCE=dict(NXE=44, ArFi=131, KrF=78, dry_etch_chamber=1660,
               deposition_platform=316, metrology=176, inspection=245,
               rf_generator=5042, matcher=3851)
SCANNERS=dict(NXE=220, ArFi=295, KrF=330)
PASS_CASES=dict(low=(3,12,15),central=(5,20,19),high=(7,30,23))


def supply_screen(annual, ref, share, years):
    """Whole delivery slots over a specified procurement window."""
    demand=ceil(annual*years-1e-10)
    allocated=floor(ref*share*years+1e-10)
    return dict(yearly_fraction=annual/ref, requested=demand, illustrative_slots=allocated,
                shortfall=max(0,demand-allocated), min_window_share=demand/(ref*years))


def row(n, life, extension, key, share, years):
    data=fab.renewal(n,life,.6,extension)
    if key:
        ref=REFERENCE[key]
        data.update(reference=ref,
                    direct=supply_screen(data['replacement_new'],ref,share,years),
                    refurb=supply_screen(data['refurbished_route_new'],ref,share,years))
    return data


def scanners(passes):
    out={}
    for (key,rate),p in zip(SCANNERS.items(),passes):
        by_site=[fab.litho(wpm,p,rate,0)['active'] for wpm in SITES]
        # Only the count is used. No energy estimate for DUV from this calculation.
        out[key]=dict(passes=p,rate=rate,active=by_site,
                       annual_passes_at_plan=sum(SITES)*12*.85*p,
                       with_reserve=sum(by_site)+len(SITES))
    return out


def sized_sites(scale):
    # Apply area-specific rounding before summing across sites.
    rows={}
    for area in ('dry_etch','dielectric','thin_films','litho_metrology',
                 'film_metrology','defectivity'):
        ref=fab.AREAS[area][0]
        rows[area]=[ceil(ref*scale*s/REFERENCE_WPM) for s in SITES]
    return rows


def cluster_count(counts,group_counts,per_platform):
    """Pooling minimum and grouping sensitivity. Uniform split is a scenario."""
    pool,balanced,bound=0,0,0
    for ns,g in zip(counts,group_counts):
        for n in ns:
            a,b=divmod(n,g)
            pool+=ceil(n/per_platform)
            balanced+=b*ceil((a+1)/per_platform)+(g-b)*ceil(a/per_platform)
            # At most k-1 unused positions per compatible group.
            bound+=(n+min(g,n)*(per_platform-1))//per_platform
    assert pool<=balanced<=bound
    return dict(pooled=pool,by_group=balanced,upper_bound=bound)


def evaluate(share=.05,years=5,scale=1.,rf=2,packing=3,life=10):
    if not (0<=share<=1 and years>0 and scale>0 and rf>=1 and packing>=1 and life>0):
        raise ValueError("Invalid screening inputs")
    areas=sized_sites(scale)
    scanners_grid={k:scanners(p) for k,p in PASS_CASES.items()}
    equipment={k:row(v['with_reserve'],20,5,k,share,years)
               for k,v in scanners_grid['central'].items()}
    clusters={k:dict(etch=cluster_count([areas['dry_etch']],[21],k),
                     deposition=cluster_count([areas['dielectric'],areas['thin_films']],[10,11],k))
              for k in sorted({2,3,packing})}
    selected=clusters[packing]
    n_etch=sum(areas['dry_etch'])
    n_dep=sum(areas['thin_films'])+sum(areas['dielectric'])
    n_met=sum(areas['litho_metrology'])+sum(areas['film_metrology'])
    n_ins=sum(areas['defectivity'])
    for name,n in [('dry_etch_chamber',n_etch),('etch_platform',selected['etch']['by_group']),
                   ('deposition_chamber',n_dep),('deposition_platform',selected['deposition']['by_group']),
                   ('metrology',n_met),('inspection',n_ins),
                   ('rf_generator',n_etch*rf),('matcher',n_etch*rf)]:
        equipment[name]=row(n,life,4,name if name in REFERENCE else None,share,years)
    # For a 10,000 dry-pump/year reference line, only compatible dry pumps count.
    pumps=upkeep.pumps(sum(SITES))
    dry={pct:dict(new=pumps['replacement_new']*pct/100,
                  share_of_line=pumps['replacement_new']*pct/100/10000)
         for pct in (25,50,75,100)}
    # Extra RF service replacements outside machine renewal; life tied to host
    # for embedded units. Only irreparable modules become additional new orders.
    embedded=equipment['rf_generator']['refurbished_route_new']
    rf_spares={f:dict(work_orders=n_etch*rf*f,new_spares=n_etch*rf*f*.20,
                      total_new=embedded+n_etch*rf*f*.20) for f in (0,.05,.10)}
    for v in rf_spares.values():
        v["matcher_screen"]=supply_screen(v['total_new'],REFERENCE['matcher'],share,years)
        v["generator_screen"]=supply_screen(v['total_new'],REFERENCE['rf_generator'],share,years)
    max_rate=(equipment['matcher']['refurb']['illustrative_slots']/years-embedded)/(n_etch*rf*.20)
    for k,r in equipment.items():
        if 'refurb' in r:
            slots=r['refurb']['illustrative_slots']
            r['life_needed_at_allocated_slots']=r['installed']*years/slots if slots else None
    # ASML's 208 units include inspection and metrology, not a single product.
    gap=equipment['metrology']['refurb']['shortfall']
    auxiliary=dict(other_metrology_units=gap,relative_to_asml_combined=gap/(208*years),
                   etch_fraction_of_lam_base_100k=n_etch/100000,
                   # Conditional second sourcing. No share presumed actually available.
                   max_matcher_service_fraction=max_rate if max_rate>=0 else None)
    return dict(auxiliary=auxiliary,assumptions=dict(share=share,years=years,scale=scale,rf=rf,
                                 packing=packing,life=life,reference_wpm=REFERENCE_WPM),
                scanners=scanners_grid,areas=areas,clusters=clusters,equipment=equipment,
                dry_pump_scenarios=dry,rf_service=rf_spares)


def check(data):
    a=data['assumptions']
    e=data['equipment']
    assert e['NXE']['installed']==upkeep.upkeep(SITES)['renewal']['front_EUV']['installed']
    assert data['rf_service'][0]['matcher_screen']==e['matcher']['refurb']
    for k,v in data['clusters'].items():
        for name in ('etch','deposition'):
            assert v[name]['by_group']*k>=e['dry_etch_chamber' if name=='etch' else 'deposition_chamber']['installed']
    for key,r in e.items():
        life,extension=(20,5) if key in SCANNERS else (a['life'],4)
        assert isclose(r['refurbished_route_new']*life+r['annual_refurbishments']*extension,
                       r['installed'])
        if key in REFERENCE:
            for mode in ('direct','refurb'):
                s=r[mode]
                assert s['shortfall']==max(0,s['requested']-s['illustrative_slots'])
                assert s['min_window_share']+1e-12>=s['yearly_fraction']
    assert e['rf_generator']['installed']==e['matcher']['installed']==a['rf']*e['dry_etch_chamber']['installed']
    assert isclose(data['dry_pump_scenarios'][100]['new'],892.8)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--share',type=float,default=.05,help='Illustrative compatible uncommitted share')
    p.add_argument('--years',type=int,default=5)
    p.add_argument('--scale',type=float,default=1.,help='Relative load for non-lithography areas')
    p.add_argument('--rf',type=int,default=2,help='RF pairs per modelled dry etch chamber')
    p.add_argument('--packing',type=int,default=3,help='Chamber positions per platform')
    p.add_argument('--life',type=int,default=10,help='Initial years outside lithography')
    out=evaluate(**vars(p.parse_args()))
    check(out)
    print(json.dumps(out,indent=2,ensure_ascii=False))
