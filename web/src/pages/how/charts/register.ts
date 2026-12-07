/**
 * The ECharts parts only How it works needs (the Sankey of chart c and legends), registered here so they load with
 * this page and not with the Overview.
 */
import { SankeyChart } from 'echarts/charts';
import { LegendComponent } from 'echarts/components';
import { echarts } from '../../../charts/echarts';

echarts.use([SankeyChart, LegendComponent]);
