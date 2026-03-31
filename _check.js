
// ── Tab 切换 ──
let compLoaded = false, corrLoaded = false;

document.querySelectorAll('.analysis-tab').forEach(tab => {
    tab.addEventListener('click', () => {
        document.querySelectorAll('.analysis-tab').forEach(t => t.classList.remove('active'));
        document.querySelectorAll('.analysis-panel').forEach(p => p.classList.remove('active'));
        tab.classList.add('active');
        document.getElementById('panel-' + tab.dataset.tab).classList.add('active');

        // 自动加载数据（首次切换时）
        if (tab.dataset.tab === 'comparison' && !compLoaded) {
            loadComparison();
            compLoaded = true;
        }
        if (tab.dataset.tab === 'correlation' && !corrLoaded) {
            loadCorrelation();
            corrLoaded = true;
        }
    });
});

const COLORS = ['#10b981','#3b82f6','#06b6d4','#f59e0b','#ef4444','#8b5cf6','#ec4899','#f97316','#14b8a6','#6366f1','#a855f7','#e11d48'];

function cityColors(n) { return COLORS.slice(0, n); }

const tooltipStyle = { backgroundColor:'rgba(15,31,61,0.9)', borderColor:'rgba(37,99,235,0.2)', textStyle:{color:'#f1f5f9'} };
const axisLabelStyle = { color:'#64748b' };
const splitLineStyle = { lineStyle:{color:'rgba(148,163,184,0.06)'} };

// ── 趋势分析 ──
let trendAqiChart, hourlyChart, pollutantTrendChart, monthlyTrendChart, seasonalChart;

function initTrendCharts() {
    trendAqiChart = echarts.init(document.getElementById('trendAqiChart'));
    hourlyChart = echarts.init(document.getElementById('hourlyChart'));
    pollutantTrendChart = echarts.init(document.getElementById('pollutantTrendChart'));
    monthlyTrendChart = echarts.init(document.getElementById('monthlyTrendChart'));
    seasonalChart = echarts.init(document.getElementById('seasonalChart'));
}

async function loadTrend() {
    const city = document.getElementById('trendCity').value;
    const days = document.getElementById('trendDays').value;

    const [trendRes, hourlyRes, pollRes, monthlyRes, seasonalRes] = await Promise.all([
        fetch(`/api/trend/city?city=${city}&days=${days}`).then(r=>r.json()),
        fetch(`/api/trend/hourly?city=${city}`).then(r=>r.json()),
        fetch(`/api/trend/city?city=${city}&days=${days}`).then(r=>r.json()),
        fetch(`/api/trend/monthly?city=${city}`).then(r=>r.json()),
        fetch(`/api/trend/seasonal?city=${city}`).then(r=>r.json()),
    ]);

    // AQI 趋势
    trendAqiChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:trendRes.dates,axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:[{name:'AQI',type:'line',smooth:true,data:trendRes.aqi_values,
            lineStyle:{color:'#10b981',width:2.5},itemStyle:{color:'#10b981'},symbol:'circle',symbolSize:5,
            areaStyle:{color:new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:'rgba(16,185,129,0.2)'},{offset:1,color:'rgba(16,185,129,0)'}])},
            markLine:{data:[{yAxis:50,name:'优',lineStyle:{color:'#10b981',type:'dashed'}},{yAxis:100,name:'良',lineStyle:{color:'#f59e0b',type:'dashed'}},{yAxis:150,name:'轻度',lineStyle:{color:'#f97316',type:'dashed'}}]}
        }]
    });

    // 24小时变化
    hourlyChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        grid:{left:'3%',right:'4%',bottom:'3%',top:30,containLabel:true},
        xAxis:{type:'category',data:hourlyRes.hours.map(h=>h+':00'),axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:[{type:'bar',data:hourlyRes.aqi_values,
            itemStyle:{color:function(p){return p.value<=50?'#10b981':p.value<=100?'#f59e0b':p.value<=150?'#f97316':'#ef4444';},borderRadius:[4,4,0,0]}}
    });

    // 污染物趋势
    const pollutants = pollRes.pollutant_values || {};
    pollutantTrendChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        legend:{data:Object.keys(pollutants).map(k=>k.toUpperCase()),top:0,textStyle:{color:'#94a3b8',fontSize:11}},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:pollRes.dates,axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',axisLabel:axisLabelStyle,...splitLineStyle},
        series:Object.entries(pollutants).map(([k,v],i)=>({name:k.toUpperCase(),type:'line',smooth:true,data:v,lineStyle:{color:COLORS[i%COLORS.length],width:2},itemStyle:{color:COLORS[i%COLORS.length]},symbol:'none'}))
    });

    // 月度趋势
    const mMonths = monthlyRes.months || [];
    const mCities = Object.keys(monthlyRes.city_data || {});
    monthlyTrendChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        legend:{data:mCities.slice(0,6),top:0,textStyle:{color:'#94a3b8',fontSize:11}},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:mMonths,axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:mCities.slice(0,6).map((c,i)=>({name:c,type:'line',smooth:true,data:monthlyRes.city_data[c],lineStyle:{color:COLORS[i%COLORS.length],width:2},itemStyle:{color:COLORS[i%COLORS.length]},symbol:'circle',symbolSize:4,connectNulls:true}))
    });

    // 季节性分析
    const seasons = seasonalRes.seasons || ['春','夏','秋','冬'];
    const sCities = Object.keys(seasonalRes.city_data || {});
    const seasonBarColors = ['#10b981','#f59e0b','#f97316','#3b82f6'];
    seasonalChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        legend:{data:sCities.slice(0,6),top:0,textStyle:{color:'#94a3b8',fontSize:11}},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:seasons,axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:sCities.slice(0,6).map((c,i)=>({name:c,type:'bar',data:seasonalRes.city_data[c],barMaxWidth:28,
            itemStyle:{color:COLORS[i%COLORS.length],borderRadius:[4,4,0,0]}}
    });
}

// ── 对比分析 ──
let multiCityChart, rankingChart, regionalChart, boxplotChart;

function initCompCharts() {
    multiCityChart = echarts.init(document.getElementById('multiCityChart'));
    rankingChart = echarts.init(document.getElementById('rankingChart'));
    regionalChart = echarts.init(document.getElementById('regionalChart'));
    boxplotChart = echarts.init(document.getElementById('boxplotChart'));
}

async function loadComparison() {
    const cities = Array.from(document.getElementById('compCities').selectedOptions).map(o=>o.value);
    const days = document.getElementById('compDays').value;

    const [dailyRes, rankRes, regionRes, boxRes] = await Promise.all([
        fetch(`/api/comparison/multi_city?cities[]=${cities.join('&cities[]=')}&days=${days}`).then(r=>r.json()),
        fetch('/api/comparison/ranking').then(r=>r.json()),
        fetch('/api/comparison/regional').then(r=>r.json()),
        fetch('/api/comparison/boxplot').then(r=>r.json()),
    ]);

    // 多城市对比
    const colors = cityColors(dailyRes.series?.length || 0);
    multiCityChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        legend:{data:dailyRes.series?.map(s=>s.name)||[],top:0,textStyle:{color:'#94a3b8'}},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:dailyRes.dates,axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:(dailyRes.series||[]).map((s,i)=>({name:s.name,type:'line',smooth:true,data:s.values,lineStyle:{color:colors[i],width:2},itemStyle:{color:colors[i]},symbol:'circle',symbolSize:5}))
    });

    // 排名
    const sorted = [...rankRes].sort((a,b)=>a.aqi-b.aqi);
    rankingChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        grid:{left:'3%',right:'10%',bottom:'3%',top:10,containLabel:true},
        xAxis:{type:'value',axisLabel:axisLabelStyle,...splitLineStyle},
        yAxis:{type:'category',data:sorted.map(c=>c.city),axisLabel:{color:'#94a3b8',fontSize:12},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}}},
        series:[{type:'bar',data:sorted.map(c=>c.aqi),barWidth:16,
            itemStyle:{borderRadius:[0,6,6,0],color:function(p){return p.value<=50?'#10b981':p.value<=100?'#f59e0b':p.value<=150?'#f97316':'#ef4444';}},
            label:{show:true,position:'right',color:'#94a3b8',fontSize:11,formatter:'{c}'}
        }]
    });

    // 区域对比
    regionalChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        legend:{data:['平均AQI','城市数'],top:0,textStyle:{color:'#94a3b8'}},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:regionRes.regions,axisLabel:axisLabelStyle,axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:[{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},{type:'value',name:'城市数',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,max:10}],
        series:[{name:'平均AQI',type:'bar',data:regionRes.avg_aqi,barWidth:30,itemStyle:{borderRadius:[6,6,0,0],color:new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:'#10b981'},{offset:1,color:'#06b6d4'}])}},
                 {name:'城市数',type:'line',yAxisIndex:1,data:regionRes.city_count,lineStyle:{color:'#f59e0b',width:2,type:'dashed'},itemStyle:{color:'#f59e0b'},symbol:'circle',symbolSize:8}]
    });

    // 箱线图
    const bCities = boxRes.cities || [];
    const bData = boxRes.box_data || [];
    const boxSource = bData.map(d => [d.lower_whisker, d.Q1, d.median, d.Q3, d.upper_whisker]);
    const meanVals = bData.map(d => d.mean);
    boxplotChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'item',...tooltipStyle},
        grid:{left:'3%',right:'4%',bottom:'3%',top:20,containLabel:true},
        xAxis:{type:'category',data:bCities,axisLabel:{color:'#94a3b8',fontSize:11,rotate:20},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitLine:splitLineStyle},
        yAxis:{type:'value',name:'AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:[
            {type:'boxplot',data:boxSource,
                itemStyle:{color:'rgba(16,185,129,0.15)',borderColor:'#10b981'},
                emphasis:{itemStyle:{borderColor:'#10b981',shadowBlur:5,shadowColor:'rgba(16,185,129,0.3)'}},
                boxWidth:['30%','60%']},
            {type:'scatter',data:meanVals,
                itemStyle:{color:'#ef4444'},symbol:'circle',symbolSize:7,z:10}
        ]
    });
}

// ── 相关性分析 ──
let corrMatrixChart, weatherCorrChart, extremeWeatherChart, scatterChart;

function initCorrCharts() {
    corrMatrixChart = echarts.init(document.getElementById('corrMatrixChart'));
    weatherCorrChart = echarts.init(document.getElementById('weatherCorrChart'));
    extremeWeatherChart = echarts.init(document.getElementById('extremeWeatherChart'));
    scatterChart = echarts.init(document.getElementById('scatterChart'));
}

async function loadCorrelation() {
    const city = document.getElementById('corrCity').value;
    const params = city ? `?city=${city}` : '';

    const [corrRes, wCorrRes, extRes, scatterRes] = await Promise.all([
        fetch(`/api/correlation/pollutant${params}`).then(r=>r.json()),
        fetch(`/api/correlation/weather${params}`).then(r=>r.json()),
        fetch('/api/correlation/extreme_weather').then(r=>r.json()),
        fetch('/api/correlation/scatter').then(r=>r.json()),
    ]);

    // 相关性热力图
    const cols = corrRes.columns || [];
    const matrix = corrRes.matrix || [];
    const heatData = [];
    for(let i=0;i<matrix.length;i++) for(let j=0;j<matrix[i].length;j++) heatData.push([j,i,matrix[i][j]]);

    corrMatrixChart.setOption({
        backgroundColor:'transparent',
        tooltip:{formatter:function(p){return `${cols[p.data[1]]} vs ${cols[p.data[0]]}<br>相关系数: <b>${p.data[2]}</b>`;}},
        grid:{left:80,right:40,top:10,bottom:40},
        xAxis:{type:'category',data:cols,axisLabel:{color:'#94a3b8',fontSize:11,rotate:0},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitArea:{show:false}},
        yAxis:{type:'category',data:cols,axisLabel:{color:'#94a3b8',fontSize:11},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}},splitArea:{show:false}},
        visualMap:{min:-1,max:1,calculable:true,orient:'horizontal',left:'center',bottom:0,inRange:{color:['#3b82f6','#0a1628','#ef4444']},textStyle:{color:'#94a3b8'},text:['正相关','负相关']},
        series:[{type:'heatmap',data:heatData,label:{show:true,fontSize:10,color:'#94a3b8',formatter:function(p){return p.data[2].toFixed(2);}},itemStyle:{borderWidth:2,borderColor:'#0a1628'}}]
    });

    // 污染物-气象相关性
    const pNames = wCorrRes.pollutants || [];
    const wNames = wCorrRes.weather || [];
    const wMatrix = wCorrRes.matrix || [];
    const wHeat = [];
    for(let i=0;i<wMatrix.length;i++) for(let j=0;j<wMatrix[i].length;j++) wHeat.push([j,i,wMatrix[i][j]]);

    weatherCorrChart.setOption({
        backgroundColor:'transparent',
        tooltip:{formatter:function(p){return `${pNames[p.data[1]]} vs ${wNames[p.data[0]]}<br>相关系数: <b>${p.data[2].toFixed(3)}</b>`;}},
        grid:{left:60,right:30,top:10,bottom:40},
        xAxis:{type:'category',data:wNames,axisLabel:{color:'#94a3b8',fontSize:11},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}}},
        yAxis:{type:'category',data:pNames,axisLabel:{color:'#94a3b8',fontSize:11},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}}},
        visualMap:{min:-1,max:1,calculable:true,orient:'horizontal',left:'center',bottom:0,inRange:{color:['#3b82f6','#0a1628','#ef4444']},textStyle:{color:'#94a3b8'}},
        series:[{type:'heatmap',data:wHeat,label:{show:true,fontSize:10,color:'#94a3b8',formatter:p=>p.data[2].toFixed(2)},itemStyle:{borderWidth:2,borderColor:'#0a1628'}}]
    });

    // 极端天气
    const groups = [
        {label:'温度',items:[{k:'高温',v:extRes['高温']},{k:'常温',v:extRes['常温']}]},
        {label:'风速',items:[{k:'大风',v:extRes['大风']},{k:'无风',v:extRes['无风']}]},
        {label:'湿度',items:[{k:'高湿',v:extRes['高湿度']},{k:'低湿',v:extRes['低湿度']}]},
        {label:'降水',items:[{k:'有雨',v:extRes['有降水']},{k:'无雨',v:extRes['无降水']}]},
    ];
    extremeWeatherChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis',...tooltipStyle},
        legend:{data:groups.map(g=>g.label),top:0,textStyle:{color:'#94a3b8'}},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'category',data:groups.map(g=>g.items.map(i=>i.k)).flat(),axisLabel:{color:'#94a3b8',fontSize:11,rotate:15},axisLine:{lineStyle:{color:'rgba(148,163,184,0.15)'}}},
        yAxis:{type:'value',name:'平均AQI',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,...splitLineStyle},
        series:groups.map((g,gi)=>({
            name:g.label,type:'bar',data:g.items.map((item,idx)=>{
                const offset = gi * g.items.length;
                return {value:item.v?.avg_aqi||0,itemStyle:{borderRadius:[4,4,0,0],color:idx===0?'#ef4444':'#10b981'}};
            }),
            barGap:'30%',barCategoryGap:'40%'}
        }))
    });

    // 散点图
    const scatterSeries = (scatterRes.series || []).map((s, i) => ({
        name: s.name, type: 'scatter',
        data: s.data.map(d => [d.pm25, d.pm10]),
        symbolSize: function(val) { return Math.max(4, Math.min(12, val[1] / 15)); },
        itemStyle: { color: COLORS[i % COLORS.length], opacity: 0.6 },
        emphasis: { itemStyle: { opacity: 1, borderWidth: 2 } }
    }));
    scatterChart.setOption({
        backgroundColor:'transparent',
        tooltip:{trigger:'item',...tooltipStyle,
            formatter:function(p){return `${p.seriesName}<br>PM2.5: <b>${p.data[0]}</b><br>PM10: <b>${p.data[1]}</b>`;}},
        legend:{data:(scatterRes.series||[]).map(s=>s.name),top:0,textStyle:{color:'#94a3b8',fontSize:10},type:'scroll'},
        grid:{left:'3%',right:'4%',bottom:'3%',top:40,containLabel:true},
        xAxis:{type:'value',name:'PM2.5',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,
            splitLine:{lineStyle:{color:'rgba(148,163,184,0.06)'}}},
        yAxis:{type:'value',name:'PM10',nameTextStyle:{color:'#64748b'},axisLabel:axisLabelStyle,
            splitLine:{lineStyle:{color:'rgba(148,163,184,0.06)'}}},
        series: scatterSeries
    });
}

// ── 初始化 ──
window.addEventListener('DOMContentLoaded', () => {
    initTrendCharts();
    initCompCharts();
    initCorrCharts();
    loadTrend();
});

window.addEventListener('resize', () => {
    trendAqiChart?.resize(); hourlyChart?.resize(); pollutantTrendChart?.resize(); monthlyTrendChart?.resize(); seasonalChart?.resize();
    multiCityChart?.resize(); rankingChart?.resize(); regionalChart?.resize(); boxplotChart?.resize();
    corrMatrixChart?.resize(); weatherCorrChart?.resize(); extremeWeatherChart?.resize(); scatterChart?.resize();
});
