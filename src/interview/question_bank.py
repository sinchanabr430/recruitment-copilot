"""Offline interview question bank.

Each technical question is (difficulty, question, key_points). A key point is a set of alternative keywords
separated by "|"; an answer covers the point when it contains any of them. The first keyword is the label shown in
feedback.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

Q = Tuple[str, str, List[str]]

SKILL_QUESTIONS: Dict[str, List[Q]] = {
    "Python": [
        ("easy", "What is the difference between a list and a tuple in Python?",
         ["mutable|can be changed", "immutable|cannot be changed|fixed", "tuple|hashable|dictionary key|faster"]),
        ("medium", "Explain how decorators work in Python and give a real use case.",
         ["function|callable", "wrapper|wraps|modif", "logging|timing|authentication|cache|retry"]),
        ("hard", "How does Python manage memory, and what is the GIL?",
         ["reference count|garbage collect", "gil|global interpreter lock", "thread|multiprocess|concurren"]),
    ],
    "SQL": [
        ("easy", "What is the difference between INNER JOIN and LEFT JOIN?",
         ["inner|only matching", "left|all rows from the left|null", "join|combine|tables"]),
        ("medium", "How would you find the second highest salary in a table?",
         ["order by|rank|dense_rank|row_number", "limit|offset|subquery|max", "distinct|duplicate|tie"]),
        ("hard", "How do indexes work, and when can they hurt performance?",
         ["b-tree|tree|lookup|faster read", "write|insert|update|slower", "selectivity|too many|storage|execution plan"]),
    ],
    "Machine Learning": [
        ("easy", "Explain overfitting and two ways to reduce it.",
         ["overfit|memoriz|training data", "regulariz|dropout|l1|l2", "cross-validation|more data|simpler model|early stopping"]),
        ("medium", "What is the difference between bagging and boosting?",
         ["bagging|parallel|bootstrap", "boosting|sequential|errors|weak learner", "variance|bias|random forest|xgboost|gradient"]),
        ("hard", "How do you handle an imbalanced dataset?",
         ["resampl|oversampl|undersampl|smote", "class weight|cost-sensitive", "precision|recall|f1|auc|metric"]),
    ],
    "Deep Learning": [
        ("easy", "What is backpropagation?",
         ["gradient", "chain rule|derivative", "weights|update|loss"]),
        ("medium", "What causes vanishing gradients and how do you fix them?",
         ["vanishing|small gradient", "relu|activation|sigmoid", "residual|batch norm|lstm|initialization"]),
        ("hard", "Compare CNNs, RNNs and Transformers and when you would use each.",
         ["cnn|convolution|image", "rnn|lstm|sequence", "transformer|attention|parallel"]),
    ],
    "TensorFlow": [
        ("easy", "What is a tensor and how does TensorFlow use it?",
         ["multi-dimensional|array|n-dimensional", "shape|rank|dtype", "graph|computation|operations"]),
        ("medium", "How would you build, train and save a model using TensorFlow/Keras?",
         ["sequential|functional|layers", "compile|loss|optimizer", "fit|epoch|save|checkpoint"]),
    ],
    "PyTorch": [
        ("easy", "How does autograd work in PyTorch?",
         ["gradient|backward", "computation graph|tensor|requires_grad", "dynamic|automatic"]),
        ("medium", "Describe a typical PyTorch training loop.",
         ["dataloader|batch", "zero_grad|optimizer", "loss|backward|step"]),
    ],
    "Natural Language Processing": [
        ("easy", "What is tokenization and why is it needed?",
         ["split|token|words|subword", "vocabulary|embedding|model input", "preprocess|clean|normali"]),
        ("medium", "How do word embeddings differ from bag-of-words?",
         ["dense|vector", "semantic|meaning|similar", "sparse|count|tf-idf|context"]),
        ("hard", "Explain the attention mechanism and why Transformers replaced RNNs.",
         ["attention|query|key|value", "parallel|long-range|context", "rnn|sequential|bottleneck"]),
    ],
    "Pandas": [
        ("easy", "How do you handle missing values in a Pandas DataFrame?",
         ["isna|isnull|missing", "fillna|impute|mean|median", "dropna|drop"]),
        ("medium", "Explain groupby and merge with an example.",
         ["groupby|aggregate|split-apply", "merge|join|key", "example|sales|customer|column"]),
    ],
    "NumPy": [
        ("easy", "Why is NumPy faster than plain Python lists?",
         ["vectoriz|vectorised", "contiguous|memory|c arrays|compiled", "broadcast|homogeneous|dtype"]),
    ],
    "Statistics": [
        ("easy", "What is the difference between mean, median and mode, and when is each useful?",
         ["mean|average", "median|outlier|skew", "mode|most frequent"]),
        ("medium", "Explain p-value and confidence interval in plain language.",
         ["null hypothesis|significan", "probability|extreme|chance", "interval|range|95"]),
    ],
    "Data Visualization": [
        ("easy", "How do you choose between a bar chart, a line chart and a scatter plot?",
         ["bar|categor", "line|trend|time", "scatter|relationship|correlation"]),
        ("medium", "What makes a dashboard effective for decision makers?",
         ["audience|stakeholder|user", "kpi|key metric|simple|clear", "filter|interactive|context|insight"]),
    ],
    "Power BI": [
        ("easy", "What is the difference between a calculated column and a measure in Power BI?",
         ["calculated column|row", "measure|aggregat|dax", "evaluat|filter context|storage|memory"]),
    ],
    "Tableau": [
        ("easy", "What is the difference between a dimension and a measure in Tableau?",
         ["dimension|categor|qualitative", "measure|numeric|aggregat", "blue|green|discrete|continuous"]),
    ],
    "Excel": [
        ("easy", "When would you use VLOOKUP/XLOOKUP and when a pivot table?",
         ["lookup|match|key", "pivot|summar|aggregat", "large|dynamic|report"]),
    ],
    "Docker": [
        ("easy", "What is the difference between a Docker image and a container?",
         ["image|template|blueprint|read-only", "container|running instance|process", "dockerfile|layer|registry"]),
        ("medium", "How do you reduce the size of a Docker image?",
         ["multi-stage|slim|alpine", "layer|cache|dockerignore", "remove|clean|only needed"]),
        ("hard", "How would you debug a container that keeps restarting?",
         ["logs|docker logs", "exit code|crash|health", "resource|memory|entrypoint|config"]),
    ],
    "Kubernetes": [
        ("easy", "What are a Pod, a Deployment and a Service in Kubernetes?",
         ["pod|smallest unit|container", "deployment|replica|rolling", "service|load balanc|network|expose"]),
        ("medium", "How does Kubernetes perform rolling updates and rollbacks?",
         ["rolling|gradual|replace pods", "rollback|rollout undo|revision", "readiness|probe|maxunavailable|health"]),
    ],
    "AWS": [
        ("easy", "What is the difference between EC2, S3 and RDS?",
         ["ec2|virtual machine|compute", "s3|object storage|bucket", "rds|managed database|relational"]),
        ("medium", "How would you design a highly available web application on AWS?",
         ["multiple availability zones|multi-az|redundan", "load balancer|elb|auto scaling", "rds|s3|cloudfront|monitor"]),
    ],
    "Azure": [
        ("easy", "What are the main Azure compute options and when would you use each?",
         ["virtual machine|vm", "app service|functions|serverless", "kubernetes|aks|container"]),
    ],
    "Git": [
        ("easy", "What is the difference between git merge and git rebase?",
         ["merge|merge commit|history", "rebase|linear|rewrite", "conflict|branch|shared"]),
        ("medium", "How do you resolve a merge conflict?",
         ["conflict markers|<<<<|both changes", "edit|choose|resolve", "commit|test|pull|communicat"]),
    ],
    "CI/CD": [
        ("easy", "What is the difference between continuous integration and continuous delivery?",
         ["integration|merge|build|test", "delivery|deploy|release", "automat|pipeline"]),
        ("medium", "What stages would you put in a CI/CD pipeline for a web application?",
         ["build|compile", "test|lint|scan", "deploy|staging|production|rollback"]),
    ],
    "Jenkins": [
        ("easy", "What is a Jenkinsfile and why use pipeline as code?",
         ["pipeline|stages", "version control|repeatable|reproducible", "declarative|scripted|agent"]),
    ],
    "Linux": [
        ("easy", "How do you find which process is using a lot of CPU or memory on Linux?",
         ["top|htop|ps", "cpu|memory|usage", "kill|nice|systemctl|investigate"]),
    ],
    "JavaScript": [
        ("easy", "What is the difference between let, const and var?",
         ["scope|block", "const|cannot be reassigned|constant", "hoist|var|function scope"]),
        ("medium", "Explain closures and the event loop in JavaScript.",
         ["closure|lexical scope|remember", "event loop|call stack|queue", "async|promise|callback|microtask"]),
        ("hard", "How do promises and async/await handle errors and concurrency?",
         ["promise|then|catch", "await|async|try", "promise.all|parallel|concurren"]),
    ],
    "TypeScript": [
        ("easy", "Why use TypeScript instead of plain JavaScript?",
         ["type|static", "compile|error|catch early", "interface|tooling|maintain"]),
    ],
    "React": [
        ("easy", "What is the difference between state and props in React?",
         ["state|internal|useState", "props|passed|parent|read-only", "render|component|update"]),
        ("medium", "How do useEffect and useMemo differ and when would you use them?",
         ["useeffect|side effect|lifecycle", "usememo|memoiz|expensive|cache", "dependency|array|re-render"]),
        ("hard", "How would you optimise a slow React application?",
         ["memo|usememo|usecallback", "lazy|code splitting|virtual|pagination", "profiler|re-render|key"]),
    ],
    "Node.js": [
        ("easy", "How does Node.js handle many requests with a single thread?",
         ["event loop|non-blocking", "async|callback|promise", "i/o|worker|cluster"]),
        ("medium", "How would you structure and secure a REST API in Node.js?",
         ["express|route|controller", "authentication|jwt|validation", "middleware|error handling|rate limit"]),
    ],
    "MongoDB": [
        ("easy", "When would you choose MongoDB over a relational database?",
         ["document|json|schema", "flexible|scal|horizontal", "relational|joins|transactions|trade"]),
        ("medium", "How do indexes and the aggregation pipeline work in MongoDB?",
         ["index|query speed", "aggregation|pipeline|stage|$match|$group", "explain|performance|compound"]),
    ],
    "HTML": [
        ("easy", "What is semantic HTML and why does it matter?",
         ["semantic|header|nav|article|section", "accessib|screen reader", "seo|maintain|meaning"]),
    ],
    "CSS": [
        ("easy", "Explain the CSS box model and the difference between flexbox and grid.",
         ["margin|padding|border", "flexbox|one-dimensional|row|column", "grid|two-dimensional|layout"]),
    ],
    "Java": [
        ("easy", "What is the difference between an interface and an abstract class in Java?",
         ["interface|contract|multiple", "abstract class|state|constructor", "implement|extend|default method"]),
        ("medium", "How does garbage collection work in Java?",
         ["heap|young|old|generation", "garbage collect|unreachable|reference", "jvm|pause|g1|tuning"]),
        ("hard", "Explain how HashMap works internally and how it handles collisions.",
         ["hash|bucket", "collision|linked list|tree", "resize|load factor|equals|hashcode"]),
    ],
    "Spring Boot": [
        ("easy", "What does Spring Boot's auto-configuration do?",
         ["auto-configur|convention", "starter|dependency", "annotation|application.properties|embedded server"]),
        ("medium", "How do you build a REST API with Spring Boot and handle errors?",
         ["restcontroller|controller|mapping", "service|repository|jpa", "exceptionhandler|controlleradvice|status code"]),
    ],
    "MySQL": [
        ("easy", "What is normalisation and when would you denormalise?",
         ["normali|redundan", "foreign key|table|1nf|2nf|3nf", "denormali|read performance|trade"]),
    ],
    "PostgreSQL": [
        ("easy", "What are transactions and ACID properties?",
         ["atomic|consisten|isolat|durab", "transaction|commit|rollback", "concurren|lock|integrity"]),
        ("medium", "How would you analyse and speed up a slow PostgreSQL query?",
         ["explain|analyze|query plan", "index|scan", "vacuum|statistics|rewrite|partition"]),
    ],
    "Django": [
        ("easy", "Explain Django's MVT architecture.",
         ["model", "view", "template|url|orm"]),
        ("medium", "How do the Django ORM, migrations and middleware work together?",
         ["orm|queryset|model", "migration|schema", "middleware|request|response"]),
    ],
    "Flask": [
        ("easy", "How is Flask different from Django?",
         ["lightweight|micro|flexible", "django|batteries|orm|admin", "blueprint|extension|route"]),
    ],
    "Selenium": [
        ("easy", "How do you handle dynamic elements and waits in Selenium?",
         ["explicit wait|webdriverwait", "implicit|timeout", "locator|xpath|css|stale"]),
    ],
}

SCENARIO_QUESTIONS: Dict[str, List[Q]] = {
    "ml": [
        ("medium", "Your model's accuracy dropped a month after deployment. How do you investigate?",
         ["data drift|distribution|concept drift", "monitor|logging|metrics", "retrain|rollback|pipeline"]),
        ("hard", "Stakeholders want a model in two weeks but the data is messy and incomplete. What do you do?",
         ["baseline|simple model|mvp", "clean|missing|quality", "communicate|trade-off|expectation"]),
        ("medium", "How would you explain a model's prediction to a non-technical manager?",
         ["feature importance|shap|lime|explain", "simple|analogy|plain language", "business|impact|decision"]),
    ],
    "data": [
        ("medium", "A dashboard number does not match what finance reports. How do you find the cause?",
         ["definition|logic|filter", "source|query|reconcile|compare", "document|stakeholder|fix"]),
        ("medium", "You are given a new dataset and one day to produce insights. Where do you start?",
         ["explor|profile|summary", "clean|missing|outlier", "question|hypothes|visuali"]),
        ("hard", "How would you prove that a new feature actually improved revenue?",
         ["a/b|experiment|control", "metric|significan|sample size", "bias|confound|duration"]),
    ],
    "web": [
        ("medium", "A page loads slowly for users on mobile. How do you find and fix the problem?",
         ["profil|lighthouse|network", "bundle|image|cache|lazy", "measure|before and after"]),
        ("medium", "A production bug appears right after a release. What do you do first?",
         ["reproduce|logs|monitor", "rollback|hotfix", "root cause|test|post-mortem"]),
        ("hard", "How would you design the frontend and API for a feature used by 100,000 users a day?",
         ["cache|cdn|pagination", "scal|load balanc|stateless", "monitor|rate limit|database"]),
    ],
    "backend": [
        ("medium", "An API endpoint became slow after data growth. How do you handle it?",
         ["profil|slow query|log", "index|cache|pagination", "load test|monitor|optimi"]),
        ("hard", "How would you make a service handle sudden traffic spikes safely?",
         ["scal|auto|horizontal", "queue|rate limit|backpressure", "cache|circuit breaker|monitor"]),
        ("medium", "Two services must stay consistent after a payment. How do you design it?",
         ["transaction|saga|idempotent", "retry|failure|compensat", "log|audit|consisten"]),
    ],
    "devops": [
        ("medium", "A deployment failed halfway in production. What are your next steps?",
         ["rollback|revert", "logs|monitor|alert", "root cause|post-mortem|communicat"]),
        ("hard", "How would you design a zero-downtime deployment pipeline?",
         ["blue-green|canary|rolling", "health check|readiness|automated test", "rollback|monitor|infrastructure as code"]),
        ("medium", "Cloud costs doubled this month. How do you find out why?",
         ["cost explorer|billing|tag", "unused|idle|oversized|right-siz", "alert|budget|reserved|autoscal"]),
    ],
    "qa": [
        ("medium", "A bug is reported that you cannot reproduce. What do you do?",
         ["environment|steps|data", "logs|screenshot|ask", "automate|regression|document"]),
        ("medium", "You have one day to test a release. How do you prioritise?",
         ["risk|critical|core", "smoke|regression|automat", "communicat|report|sign-off"]),
    ],
    "general": [
        ("medium", "You discover a serious mistake in your own work just before a deadline. What do you do?",
         ["tell|inform|transparen|communicat", "fix|correct|mitigat", "prevent|learn|process"]),
        ("medium", "How do you prioritise when several urgent tasks arrive at once?",
         ["impact|priority|urgent", "stakeholder|communicat|expectation", "plan|deadline|delegate"]),
    ],
}

BEHAVIORAL_QUESTIONS: List[Q] = [
    ("easy", "Tell me about a challenging project you worked on and what you personally contributed.",
     ["situation|project|context", "i did|my role|i built|i implemented|action", "result|outcome|impact|delivered"]),
    ("medium", "Describe a time you disagreed with a teammate. How was it resolved?",
     ["disagree|conflict|different opinion", "listen|discuss|compromise|data", "result|outcome|agreed|learn"]),
    ("medium", "Tell me about a time you had to learn a new technology quickly.",
     ["learn|course|documentation|practice", "project|apply|built", "result|delivered|confident"]),
    ("medium", "Tell me about a time you missed a deadline or made a mistake. What did you learn?",
     ["mistake|missed|delay", "took responsibility|communicat|fixed|action", "learn|prevent|improve"]),
    ("medium", "Describe a time you explained a complex technical idea to a non-technical person.",
     ["simple|analogy|plain", "audience|listener|stakeholder", "understood|feedback|result"]),
    ("hard", "Tell me about a time you led or influenced others without formal authority.",
     ["lead|initiative|influenc", "team|align|motivat|communicat", "result|outcome|success"]),
]

# role -> (skills in priority order, scenario family, keywords that identify the role)
ROLE_PROFILES: Dict[str, dict] = {
    "Data Scientist": dict(skills=["Statistics", "Machine Learning", "Python", "SQL", "Pandas", "Deep Learning"],
                           family="ml", keys=["data scientist", "scientist", "data science"]),
    "Machine Learning Engineer": dict(skills=["Machine Learning", "TensorFlow", "Python", "Docker", "SQL", "Deep Learning"],
                                      family="ml", keys=["machine learning", "ml engineer", "ai engineer", "mlops"]),
    "NLP Engineer": dict(skills=["Natural Language Processing", "Deep Learning", "PyTorch", "Python", "Machine Learning"],
                         family="ml", keys=["nlp", "language", "text"]),
    "Data Analyst": dict(skills=["SQL", "Excel", "Data Visualization", "Power BI", "Tableau", "Statistics", "Python", "Pandas"],
                         family="data", keys=["data analyst", "analyst", "business analyst", "bi "]),
    "Full Stack Developer": dict(skills=["Node.js", "React", "MongoDB", "JavaScript", "TypeScript", "HTML", "CSS", "Git"],
                                 family="web", keys=["full stack", "fullstack", "mern", "web developer"]),
    "Frontend Developer": dict(skills=["React", "CSS", "JavaScript", "HTML", "TypeScript", "Git"],
                               family="web", keys=["frontend", "front-end", "front end", "ui developer"]),
    "Java Backend Developer": dict(skills=["Java", "Spring Boot", "MySQL", "Git", "PostgreSQL"],
                                   family="backend", keys=["java", "backend", "back-end", "back end", "spring"]),
    "Python Developer": dict(skills=["Django", "Python", "PostgreSQL", "Flask", "Git", "SQL"],
                             family="backend", keys=["python developer", "python", "django", "flask"]),
    "DevOps Engineer": dict(skills=["Docker", "Kubernetes", "AWS", "CI/CD", "Linux", "Git", "Jenkins"],
                            family="devops", keys=["devops", "sre", "site reliability", "release engineer"]),
    "Cloud Engineer": dict(skills=["AWS", "Azure", "Linux", "CI/CD", "Docker", "Kubernetes"],
                           family="devops", keys=["cloud", "infrastructure", "platform engineer"]),
    "Software Tester": dict(skills=["Selenium", "SQL", "Python", "Git"],
                            family="qa", keys=["tester", "qa", "quality", "test engineer", "sdet"]),
}
