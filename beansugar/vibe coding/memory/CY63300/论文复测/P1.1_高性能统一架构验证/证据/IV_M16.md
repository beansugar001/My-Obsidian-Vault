# Table IV M16 

单位为周期。每格依次为论文 / 本次（偏差）。红色表示绝对偏差超过 5%。IV 为事件窗口对照，异常截至检出。bounds_read 代表四类读写子项，明细见 IV.csv。

|场景|BASE|SEHTAG|Extra|Sec.stalls|
|---|---|---|---|---|
|free-pool|<span style="color:#b3261e">7 / 8.00（+14.29%）</span>|<span style="color:#b3261e">11.2 / 8.00（-28.57%）</span>|<span style="color:#b3261e">4.2 / 0.00（-100.00%）</span>|<span style="color:#b3261e">3 / 5.00（+66.67%）</span>|
|reuse|<span style="color:#b3261e">6.5 / 8.00（+23.08%）</span>|<span style="color:#b3261e">9.3 / 8.00（-13.98%）</span>|<span style="color:#b3261e">2.8 / 0.00（-100.00%）</span>|<span style="color:#b3261e">2 / 5.00（+150.00%）</span>|
|near-full|<span style="color:#b3261e">7.1 / 8.00（+12.68%）</span>|<span style="color:#b3261e">18.5 / 23.00（+24.32%）</span>|<span style="color:#b3261e">11.4 / 15.00（+31.58%）</span>|<span style="color:#b3261e">10.2 / 20.00（+96.08%）</span>|
|normal|<span style="color:#b3261e">5.4 / 5.00（-7.41%）</span>|<span style="color:#b3261e">9.8 / 7.00（-28.57%）</span>|<span style="color:#b3261e">4.4 / 2.00（-54.55%）</span>|<span style="color:#b3261e">3.2 / 4.00（+25.00%）</span>|
|df|—|<span style="color:#b3261e">7.5 / 6.00（-20.00%）</span>|—|<span style="color:#b3261e">2.5 / 5.00（+100.00%）</span>|
|LDhit|—|<span style="color:#b3261e">2 / 1.00（-50.00%）</span>|—|<span style="color:#b3261e">0.1 / 0.00（-100.00%）</span>|
|LDmiss|—|<span style="color:#b3261e">5.2 / 4.00（-23.08%）</span>|—|<span style="color:#b3261e">3.2 / 3.00（-6.25%）</span>|
|CheckedHit|<span style="color:#b3261e">2 / 1.00（-50.00%）</span>|<span style="color:#b3261e">2.1 / 1.00（-52.38%）</span>|<span style="color:#b3261e">0.1 / 0.00（-100.00%）</span>|<span style="color:#b3261e">0.1 / 0.00（-100.00%）</span>|
|CheckedMiss|<span style="color:#b3261e">2 / 1.00（-50.00%）</span>|<span style="color:#b3261e">5.1 / 4.00（-21.57%）</span>|3.1 / 3.00（-3.23%）|3 / 3.00（+0.00%）|
|Bounds/UAF|—|<span style="color:#b3261e">9.6 / 1.00（-89.58%）</span>|—|<span style="color:#b3261e">3.7 / 0.00（-100.00%）</span>|
