Badcase Extractor模块定义：
参数：
输入json路径1
输出json路径2

逻辑
读入json，内容如下：
{
  "accuracy": 0.32,
  "correct_count": 32,
  "total_valid": 100,
  "evaluations": [
    {
      "problem_id": "prob_7c9f0fdae6c771947a3e89b6",
      "correct": true,
      "reason": "xxx",
      "true_answer": "Set to 1",
      "model_output": "xxx"
    },
    {
      "problem_id": "prob_cb1d1e3c8384e3a5ebcd5fcf",
      "correct": false,
      "reason": "xxx",
      "true_answer": "waveform A",
      "model_output": "xxx"
    }
  ]
}

选择其evaluations内correct标记为false的元素
提取至指定json，样式如下：
[
    {
        "problem_id": "prob_cb1d1e3c8384e3a5ebcd5fcf",
        "correct": false,
        "reason": "xxx",
        "true_answer": "waveform A",
        "model_output": "xxx"
        // 上面内容保留原样

        "human_judge": 
        // 这个为新增字段
    },
    {...},
    ...
]


Badcase Human Tagger模块定义：
输入json路径1
输出json路径2

输入样式如下:
[
  {
    "problem_id": "prob_cb1d1e3c8384e3a5ebcd5fcf",
    "correct": false,
    "reason": "标准答案明确是“waveform A”，而模型预测结果的最终结论是“信息不足，无法确定选项”，没有给出A这一答案，因此与标准答案不一致。",
    "true_answer": "waveform A",
    "model_output": "xxx"
  },
  {
    "problem_id": "prob_44327d5a169d00e0ba28bb84",
    "correct": false,
    "reason": "模型预测结果的最终结论是“B. XOR gate”，而标准答案是“XNOR gate”，两者不是同一选项，表达的意思不一致，因此模型做错了。",
    "true_answer": "XNOR gate",
    "model_output": "xxx"
  },
  {...},
  ...
]

逻辑如下：
读取json之后，按顺序展示json每个元素的内容
对每个元素，先展示，然后会提供一个标注输入框，输入之后按下enter表示标注完这个题

输出如下：
[
  {
    "problem_id": "prob_cb1d1e3c8384e3a5ebcd5fcf",
    "correct": false,
    "reason": "标准答案明确是“waveform A”，而模型预测结果的最终结论是“信息不足，无法确定选项”，没有给出A这一答案，因此与标准答案不一致。",
    "true_answer": "waveform A",
    "model_output": "xxx",
    // 上面保留原样

    "human_judge": "xxx"
    // 这是诊断结果
  },
  {
    "problem_id": "prob_44327d5a169d00e0ba28bb84",
    "correct": false,
    "reason": "模型预测结果的最终结论是“B. XOR gate”，而标准答案是“XNOR gate”，两者不是同一选项，表达的意思不一致，因此模型做错了。",
    "true_answer": "XNOR gate",
    "model_output": "xxx",

    "human_judge": "xxx"
  },
  {...},
  ...
]