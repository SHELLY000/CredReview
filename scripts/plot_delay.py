# SPDX-License-Identifier: MIT
"""Draw the manuscript's Figure 5 from the selected matched cohorts."""
import csv
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


def plot(source, dest):
    with (source/"delay_summary.csv").open(encoding="utf-8-sig") as stream:
        cells = {(r["scenario"],int(r["lag"]),r["policy"]):r
                 for r in csv.DictReader(stream) if r["seed"]=="all"}
    lags = (1,10,40,80,120,180)
    navy,teal,ink = "#254870","#00796C","#163447"
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":8.5,"pdf.fonttype":42})
    fig,axes = plt.subplots(1,2,figsize=(6.32,2.83),sharey=True)
    fig.subplots_adjust(left=.15,right=.982,bottom=.24,top=.745,wspace=.112)
    for ax,setting,label,n in zip(axes,["shift_four","stable_four"],
            ["a   After shift","b   Stable"],[255,380],strict=True):
        ax.set_title(label+f"   (n = {n})",loc="left",color=ink,fontsize=9.2,pad=7,weight="bold")
        ax.set(ylim=(-1,100),xlim=(-.4,5.4),xticks=range(6),xticklabels=lags,yticks=range(0,101,20))
        ax.yaxis.set_major_formatter(PercentFormatter(xmax=100))
        ax.grid(axis="y",color="#DCE5E8",linewidth=.65)
        ax.set_axisbelow(True)
        ax.spines[:].set_visible(False)
        ax.tick_params(axis="both",length=0,pad=4,colors=ink, labelsize=8)
        for key,name,c,marker,style in [("full","Full history",navy,"s","--"),
                                        ("last20","Last 20 assessments",teal,"o","-")]:
            rows=[cells[setting,lag,key] for lag in lags]
            if any(int(r["n"])!=n for r in rows):
                raise ValueError("unexpected cohort size")
            y=[100*int(r["correct"])/n for r in rows]
            ax.plot(range(6),y,linestyle=style,linewidth=1.45,color=c,marker=marker,
                    markersize=5.3 if key=="full" else 4.4,
                    markerfacecolor="white" if key=="full" else c,markeredgewidth=1.05,label=name)
    axes[0].set_ylabel("Correct / eligible",color=ink,labelpad=5)
    fig.text(.57,.04,"Delay in rounds (tested settings)",ha="center",color=ink,fontsize=8.7)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="upper center",
               bbox_to_anchor=(.535,1.01),ncol=2,frameon=False,labelcolor=ink,fontsize=8.8)
    dest.mkdir(parents=True,exist_ok=True)
    for ext in ("pdf","png"):
        fig.savefig(dest/("delay_by_policy."+ext),dpi=550,metadata={"Creator":"CredReview 0.6.2"})
    plt.close(fig)


if __name__=="__main__":
    plot(Path(sys.argv[1]),Path(sys.argv[2]))
