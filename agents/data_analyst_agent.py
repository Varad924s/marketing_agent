import pandas as pd
import ollama
from agents.search_helper import _extract_json_from_llm
from typing import List, Dict, Any
import os


class DataAnalystAgent:
    """
    Enhanced Data Analyst Agent with:
    - Robust file reading and validation
    - Q&A capability on uploaded data
    - Graceful error handling
    - Proactive suggestions
    """

    def __init__(self, socketio=None):
        self.socketio = socketio
        self.current_dataframe = None  # Store loaded data for Q&A
        self.current_file_path = None
        self.column_mapping = {}

    def _validate_file(self, file_path: str, log) -> bool:
        """Validate if file exists and is readable"""
        if not os.path.exists(file_path):
            log(f"❌ File not found: {file_path}")
            return False
        
        if not file_path.lower().endswith('.csv'):
            log(f"❌ Unsupported file type. Only CSV files are supported.")
            return False
        
        try:
            # Test read with small sample
            pd.read_csv(file_path, nrows=5)
            log("✅ File validation successful")
            return True
        except Exception as e:
            log(f"❌ File validation failed: {str(e)}")
            return False

    def _get_column_map(self, columns: List[str], log):
        """Map user's columns to standard analysis columns"""
        prompt = (
            f"A user uploaded a CSV with columns: {columns}.\n"
            "Identify columns for 'date', 'customer', and 'sales' (or 'quantity' and 'price').\n"
            "Respond ONLY with a JSON object mapping my required names to the user's column names.\n"
            "If a column isn't present, use a value of null.\n"
            "Example: {\"date_column\":\"TransactionDate\",\"customer_column\":\"ClientID\",\"sales_column\":\"TotalValue\",\"quantity_column\":null,\"price_column\":null}"
        )
        try:
            log("Mapping columns with AI...")
            resp = ollama.chat(model="mistral", messages=[{"role": "user","content": prompt}], format="json")
            mapping = _extract_json_from_llm(resp["message"]["content"]) or {}
            for k in ["date_column","customer_column","sales_column","quantity_column","price_column"]:
                mapping.setdefault(k, None)
            log(f"Column map: {mapping}")
            return mapping
        except Exception as e:
            log(f"⚠️ Fallback mapping: {e}")
            manual = {}
            for col in columns:
                lc = col.lower()
                if "date" in lc: manual["date_column"]=col
                if "customer" in lc or "client" in lc: manual["customer_column"]=col
                if "sales" in lc or "value" in lc or "total" in lc: manual["sales_column"]=col
                if "quantity" in lc or "units" in lc: manual["quantity_column"]=col
                if "price" in lc: manual["price_column"]=col
            return manual

    def _check_data_availability(self, query: str, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Check if requested data/column exists in dataframe
        Returns: {exists: bool, message: str, data: Any}
        """
        if df is None or df.empty:
            return {
                "exists": False,
                "message": "No data is currently loaded. Please upload a CSV file first.",
                "data": None
            }
        
        # Extract potential column names from query
        query_lower = query.lower()
        available_columns = df.columns.tolist()
        
        # Check if any column mentioned in query
        mentioned_columns = [col for col in available_columns if col.lower() in query_lower]
        
        return {
            "exists": True,
            "message": f"Data is available. Columns: {', '.join(available_columns)}",
            "data": df,
            "mentioned_columns": mentioned_columns
        }

    def answer_question(self, question: str, log=lambda m: print(m)) -> Dict[str, Any]:
        """
        Answer questions about the loaded data
        """
        if self.current_dataframe is None:
            return {
                "status": "error",
                "answer": "I don't have any data loaded yet. Please upload a CSV file first and I'll analyze it for you."
            }
        
        # Check data availability
        check = self._check_data_availability(question, self.current_dataframe)
        
        if not check["exists"]:
            return {
                "status": "error",
                "answer": check["message"]
            }
        
        df = check["data"]
        
        # Use LLM to answer question based on data
        try:
            # Prepare data summary for LLM
            data_summary = f"""
Available columns: {', '.join(df.columns.tolist())}
Total rows: {len(df)}
Date range: {df['date'].min() if 'date' in df else 'N/A'} to {df['date'].max() if 'date' in df else 'N/A'}
Sample data:
{df.head(3).to_string()}

Statistics:
{df.describe().to_string() if len(df) > 0 else 'No numeric data'}
"""
            
            prompt = f"""Based on this data:
{data_summary}

Answer this question: {question}

If the data doesn't contain information to answer the question, say so politely and suggest what data might be needed.
"""
            
            log("Analyzing data to answer your question...")
            resp = ollama.chat(
                model="mistral",
                messages=[{"role": "user", "content": prompt}]
            )
            
            answer = resp["message"]["content"]
            
            return {
                "status": "ok",
                "answer": answer,
                "data_available": True
            }
            
        except Exception as e:
            log(f"Error answering question: {str(e)}")
            return {
                "status": "error",
                "answer": f"I encountered an error while analyzing the data: {str(e)}. Please try rephrasing your question."
            }

    def _generate_insights_and_recommendations(self, df, total, avg, mom, log):
        """Generate actionable insights and recommendations from data analysis"""
        
        insights = []
        recommendations = []
        
        # Trend analysis
        if len(mom) > 1:
            recent_growth = mom.iloc[-1] if not mom.empty else 0
            if recent_growth > 0.05:  # 5% growth
                insights.append(f"📈 Recent growth: {recent_growth:.1%} increase in latest month")
                recommendations.append("Maintain current marketing efforts that are driving growth")
            elif recent_growth < -0.05:  # 5% decline
                insights.append(f"📉 Recent decline: {recent_growth:.1%} decrease in latest month")
                recommendations.append("Investigate causes of decline and implement recovery strategies")
        
        # Volatility analysis
        volatility = mom.std() if len(mom) > 1 else 0
        if volatility > 0.15:  # High volatility
            insights.append(f"⚠️ High sales volatility detected (±{volatility:.1%})")
            recommendations.append("Consider implementing more consistent marketing campaigns")
        
        # Seasonal patterns
        if len(df) > 6:  # At least 6 months of data
            monthly_avg = df.groupby(df['date'].dt.month)['sales'].mean()
            if len(monthly_avg) > 1:
                best_month = monthly_avg.idxmax()
                worst_month = monthly_avg.idxmin()
                insights.append(f"🗓️ Best performing month: {best_month}, Worst: {worst_month}")
                recommendations.append(f"Plan major campaigns around month {best_month}, boost efforts in month {worst_month}")
        
        # Performance assessment
        if avg > 0:
            if total > avg * len(df.groupby(df['date'].dt.to_period("M"))):
                insights.append("✅ Overall performance is above average")
                recommendations.append("Scale successful strategies to maximize growth")
            else:
                insights.append("⚡ Potential for improvement identified")
                recommendations.append("Focus on conversion optimization and customer retention")
        
        return insights, recommendations

    def analyze_csv_impl(self, file_path: str, run_id: str, log=lambda m: print(m)) -> Dict[str, Any]:
        """Core CSV analysis implementation with enhanced error handling"""
        
        # Validate file first
        if not self._validate_file(file_path, log):
            return {
                "status": "error",
                "error": "File validation failed. Please check the file and try again."
            }
        
        try:
            df = pd.read_csv(file_path)
            log(f"✅ Loaded {len(df)} rows from CSV")
            
            if df.empty:
                return {
                    "status": "error",
                    "error": "The uploaded file is empty. Please upload a file with data."
                }
            
        except Exception as e:
            log(f"❌ Failed to read CSV: {str(e)}")
            return {
                "status": "error",
                "error": f"Could not read the CSV file: {str(e)}"
            }
        
        # Map columns
        log("Mapping columns...")
        cmap = self._get_column_map(df.columns.tolist(), log)
        self.column_mapping = cmap
        
        # Rename columns
        rename = {v:k.replace("_column","") for k,v in cmap.items() if isinstance(v,str) and v in df.columns}
        df.rename(columns=rename, inplace=True)
        
        # Compute sales if needed
        if "sales" not in df and "quantity" in df and "price" in df:
            log("Calculating sales...")
            df["sales"] = pd.to_numeric(df["quantity"],errors="coerce") * pd.to_numeric(df["price"],errors="coerce")
        
        # Validate required columns
        if "date" not in df.columns:
            return {
                "status": "error",
                "error": "Could not find a date column in your data. Please ensure your CSV has a date field."
            }
        
        if "sales" not in df.columns:
            return {
                "status": "error",
                "error": "Could not find sales data. Please ensure your CSV has sales, or quantity and price columns."
            }
        
        # Parse dates
        try:
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df.dropna(subset=["date","sales"], inplace=True)
            
            if df.empty:
                return {
                    "status": "error",
                    "error": "No valid date and sales data found after processing."
                }
            
            df.sort_values("date", inplace=True)
            
        except Exception as e:
            return {
                "status": "error",
                "error": f"Error processing dates: {str(e)}"
            }
        
        # Store for Q&A
        self.current_dataframe = df.copy()
        self.current_file_path = file_path
        
        # Core calculations
        total = df["sales"].sum()
        daily = df.groupby(df["date"].dt.to_period("M"))["sales"].sum()
        avg = daily.mean()
        mom = daily.pct_change().fillna(0)
        
        # Generate insights and recommendations
        log("Generating insights and recommendations...")
        insights, recommendations = self._generate_insights_and_recommendations(df, total, avg, mom, log)
        
        # Enhanced summary
        summary = f"""📊 SALES ANALYSIS SUMMARY
        
💰 Financial Overview:
• Total Sales: ${total:,.2f}
• Average Monthly Sales: ${avg:,.2f}
• Data Period: {len(daily)} months

🔍 Key Insights:
"""
        for insight in insights:
            summary += f"• {insight}\n"
        
        summary += f"\n💡 Recommendations:\n"
        for rec in recommendations:
            summary += f"• {rec}\n"
        
        # Chart data
        labels = [str(p) for p in daily.index]
        data = daily.values.tolist()
        chart_data = {"labels": labels, "data": data}
        
        # Anomaly detection
        anomalies = mom[abs(mom) > 0.10]
        anomaly_detected = not anomalies.empty
        
        # Store context
        analysis_context = {
            "total_sales": float(total),
            "avg_monthly_sales": float(avg),
            "months_analyzed": len(daily),
            "has_anomalies": anomaly_detected,
            "insights_count": len(insights),
            "recommendations_count": len(recommendations),
            "analysis_completed": True
        }
        
        # Proactive suggestions
        proactive_suggestions = []
        
        proactive_suggestions.append({
            "type": "strategy_follow_up",
            "message": "Based on this analysis, would you like me to create a specific marketing strategy to improve your sales?",
            "action": "create_strategy", 
            "priority": "high"
        })
        
        recent_growth = mom.iloc[-1] if not mom.empty else 0
        if recent_growth < -0.05:
            proactive_suggestions.append({
                "type": "urgent_action",
                "message": f"I noticed a {abs(recent_growth):.1%} decline. Should I create an emergency recovery plan?",
                "action": "create_recovery_plan",
                "priority": "urgent"
            })
        
        if anomaly_detected:
            dates = [str(d) for d in anomalies.index]
            proactive_suggestions.append({
                "type": "anomaly_investigation", 
                "message": f"Anomalies detected in {', '.join(dates)}. Want me to investigate potential causes?",
                "action": "investigate_anomalies",
                "priority": "medium"
            })
        
        return {
            "analysis_summary": summary,
            "chart_data": chart_data,
            "insights": insights,
            "recommendations": recommendations,
            "analysis_context": analysis_context,
            "proactive_suggestions": proactive_suggestions,
            "needs_strategy": True,
            "data_loaded": True  # Flag that data is available for Q&A
        }

    def run(self, action: str, params: dict, memory=None) -> dict:
        """Main entry point for agent actions"""
        act = action.lower().strip()
        
        # Handle Q&A action
        if act in ["answer_question", "ask_question", "query_data"]:
            question = params.get("question", "")
            
            def enhanced_log(message):
                if memory:
                    memory.append_long(f"{params.get('run_id')}.log", message)
                print(f"[DataAnalyst] {message}")
            
            result = self.answer_question(question, log=enhanced_log)
            return result
        
        # Handle analysis action
        if act in ["analyze_csv","analyze csv","analyze data"]:
            run_id = params.get("run_id")
            file = params.get("file")
            
            def enhanced_log(message):
                if memory:
                    memory.append_long(f"{run_id}.log", message)
                print(f"[DataAnalyst] {message}")
            
            try:
                res = self.analyze_csv_impl(file, run_id, log=enhanced_log)
                
                # Check if analysis was successful
                if res.get("status") == "error":
                    enhanced_log(f"❌ {res.get('error')}")
                    return {"status": "error", "error": res.get("error")}
                
                # Store results in memory
                if memory and run_id:
                    memory.write_short(f"{run_id}.s1_result", res)
                    memory.write_short(f"{run_id}.analysis_context", res.get("analysis_context", {}))
                    memory.write_short(f"{run_id}.analysis_completed", True)
                    memory.write_short(f"{run_id}.needs_strategy", res.get("needs_strategy", False))
                
                enhanced_log("Analysis completed successfully with actionable insights")
                return {"status": "ok", "result": res}
                
            except Exception as e:
                enhanced_log(f"Analysis failed: {str(e)}")
                return {
                    "status": "error", 
                    "error": f"Analysis failed: {str(e)}. Please check your data and try again."
                }
        
        return {
            "status": "error", 
            "error": f"Unsupported action '{action}'. Supported actions: analyze_csv, answer_question"
        }
