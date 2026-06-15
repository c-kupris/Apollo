# ml_pipeline.py
from models import User, UserWearableMetric
from data_analyzer import DataAnalyzer
from apollo_llm import ApolloLLM

def run_inference_pipeline(user_id: int) -> str:
    """
    1. Fetch user wearable data
    2. Analyze with DataAnalyzer
    3. Feed into ApolloLLM
    4. Return recommendations as Markdown/HTML
    """

    # Fetch past 7 days of metrics
    metrics = UserWearableMetric.query.filter_by(user_id=user_id)\
        .order_by(UserWearableMetric.timestamp.desc()).limit(1000).all()

    # Structure data for DataAnalyzer
    data = {}
    for m in metrics:
        if m.metric_type not in data:
            data[m.metric_type] = []
        data[m.metric_type].append({
            "value": m.value,
            "timestamp": m.timestamp.isoformat()
        })

    # Step 1: DataAnalyzer processes raw metrics
    analyzer = DataAnalyzer()
    analysis_output = analyzer.analyze(data)
    # e.g., analysis_output = {"steps_avg": 4000, "sleep_hours_avg": 6.5, ...}

    # Step 2: ApolloLLM creates actionable recommendations
    llm = ApolloLLM()
    prompt = f"""
    You are an expert health coach. Based on this user's wearable analysis:
    {analysis_output}

    Provide evidence-based recommendations for:
    1. Dietary adjustments
    2. Fitness improvements
    3. Lifestyle and sleep habits
    Include references to published research when possible.
    """

    recommendations = llm.generate(prompt)

    return recommendations
