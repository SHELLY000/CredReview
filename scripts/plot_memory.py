# SPDX-License-Identifier: MIT
"""Create the manuscript's paired seed plot from an evaluation directory."""
import csv
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def render(source, target):
    with (source/"replication/tie_summary.csv").open(encoding="utf-8") as f:
        cells={(r["scenario"],r["phase"],int(r["seed"]),r["policy"]):int(r["correct"])
               for r in csv.DictReader(f) if r["cohort"]=="equal_unresolved" and r["seed"]!="all"}
    seeds=list(range(12,24))
    def changes(setting,phase):
        return [cells[setting,phase,i,"last20"]-cells[setting,phase,i,"full"] for i in seeds]
    stable=changes("stable_four","all")
    post=changes("shift_four","post")
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,"pdf.fonttype":42,"axes.unicode_minus":True})
    fig, ax=plt.subplots(figsize=(6.22,2.40))
    fig.subplots_adjust(left=.103,bottom=.21,top=.81,right=.982)
    ink="#193241"
    teal="#00766b"
    ax.set_axisbelow(True)
    ax.grid(axis="y",linewidth=.55,color="#dae2e7")
    ax.axhline(0,color="#687983",linewidth=.85)
    ax.scatter(seeds,post,marker="o",s=31,c=teal,label="After the switch",zorder=4)
    ax.scatter(seeds,stable,marker="s",s=28,facecolors="white",edgecolors=ink,linewidths=1.1,
               label="Stable reviewers",zorder=4)
    ax.set(xticks=seeds, xlim=(11.5,23.5),ylim=(min(-5,min(stable)-1,min(post)-1),
           max(20,max(stable)+1,max(post)+1)))
    ax.set_xlabel("Replication seed",labelpad=3,color=ink)
    ax.set_ylabel("Change in correct cases",labelpad=5,color=ink)
    ax.tick_params(axis="both",length=0,pad=3,colors=ink)
    for spine in ax.spines.values():spine.set_visible(False)
    fig.text(.033,.92,"Last 20 minus full history",weight="bold",color=ink,fontsize=9.4,va="center")
    ax.legend(loc="center right", bbox_to_anchor=(1.01,1.18),ncol=2,columnspacing=1.0,frameon=False,
              handletextpad=.45,handlelength=1.1,fontsize=8.2,labelcolor=ink)
    target.mkdir(parents=True,exist_ok=True)
    for fmt in ["pdf","png"]:
        fig.savefig(target/("memory_by_seed."+fmt),dpi=480,metadata={"Creator":"CredReview 0.6.1"} if fmt=="pdf" else {})
    plt.close(fig)
    print("Post-switch",post,"stable",stable)


if __name__=="__main__":
    render(Path(sys.argv[1]),Path(sys.argv[2]))
