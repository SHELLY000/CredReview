# SPDX-License-Identifier: MIT
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

out = Path(__file__).parent
fig, ax = plt.subplots(figsize=(9, 3.75))
fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
ax.set(xlim=(0, 9), ylim=(0, 3.75))
ax.axis("off")

def box(x, y, title, note, face="#EFF5F6", edge="#A6BFC4"):
    ax.add_patch(FancyBboxPatch((x,y),2.55,.69,boxstyle="round,pad=0.035,rounding_size=0.09",
                               facecolor=face,edgecolor=edge,linewidth=1.1))
    ax.text(x+.14,y+.45,title,fontsize=11,fontweight="bold",color="#152D3C",va="center")
    ax.text(x+.14,y+.19,note,fontsize=8.6,color="#3D5767",va="center")

def arrow(start,end,style="-",curve=0):
    ax.add_patch(FancyArrowPatch(start,end,arrowstyle="-|>",mutation_scale=12,color="#557785",
                                linewidth=1.15,linestyle=style,connectionstyle=f"arc3,rad={curve}"))

box(.25,2.76,"1. Freeze the batch","Scores, budget and policy")
box(3.20,2.76,"2. Collect ballots","Reasons, evidence and revisions")
box(6.16,2.76,"3. Seal and compare","Equal and adaptive tallies")
box(6.16,1.60,"4. Independently review","Uphold, correct or withhold","#FFF2DB","#D3AE72")
box(3.20,1.60,"5. Register the decision","External register reference")
box(.25,1.60,"6. Record later evidence","Assessments inform future batches","#E8F4ED","#94B6A7")
box(1.55,.35,"Append-only SQLite log","Versioned SHA-256 event chain","#ECF0F7","#AABAD1")
box(4.90,.35,"Independent witness","Ed25519 or optional EVM receipt","#ECF0F7","#AABAD1")
arrow((2.84,3.11),(3.14,3.11))
arrow((5.79,3.11),(6.10,3.11))
arrow((7.43,2.72),(7.43,2.34))
arrow((6.10,1.95),(5.79,1.95))
arrow((3.14,1.95),(2.84,1.95))
arrow((1.52,2.33),(1.52,2.72),"--")
arrow((4.39,1.55),(3.42,1.08),"--")
arrow((4.15,.70),(4.84,.70))
fig.savefig(out/"architecture.png",dpi=240)
fig.savefig(out/"architecture.pdf")
