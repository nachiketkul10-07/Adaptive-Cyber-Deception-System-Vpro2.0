# Adaptive Cyber Deception System Using AI

**Authors:**
Prof. Naina Sanjay Kokate, Dept. of Computer Engineering, Vishwakarma Institute Of Technology, Pune, India, naina.kokate@vit.edu  
Amey Amol Kulkarni, Dept. of Computer Engineering, Vishwakarma Institute Of Technology, Pune, India, amey.1251070935@vit.edu  
Prathamesh Vishal Kulkarni, Dept. of Computer Engineering, Vishwakarma Institute Of Technology, Pune, India, prathamesh.1251070243@vit.edu  
Nachiket Avinash Kulkarni, Dept. of Computer Engineering, Vishwakarma Institute Of Technology, Pune, India, nachiket.1251070065@vit.edu  
Aryan Sachin Kulkarni, Dept. of Computer Engineering, Vishwakarma Institute Of Technology, Pune, India, aryan.1251070850@vit.edu  

---

### Abstract
Most file access systems rely on logins and permissions, so a person using a valid account can often open sensitive files without being noticed. This paper presents ADCS, an Adaptive Cyber Deception System that checks every file request before any content is returned. The system looks at the behaviour of the user, the time, device and location of the request, how sensitive the file is, and a trust value for the user, and from these it estimates a risk score. Depending on the risk, the user gets the original file, a modified file with sensitive parts hidden, or a decoy file made at that moment. Each decoy has its own trace ID, so any later use of it can be tracked, and all decisions are stored in a hash-chained audit log. We also built an administrator console to view decisions, alerts, traces and the audit status. In a test run of 20 requests on three protected files, 9 requests got the original file, 3 got a modified file and 8 got a decoy, and the audit chain of 159 records was valid. The test set is small and the thresholds are still provisional, so more testing on larger data is needed.

**Keywords**—Cyber deception, file access protection, user behaviour analysis, risk assessment, decoy files, trust scoring, audit logging.

---

### I. INTRODUCTION
In today's digital world, computers and online systems are used to store and manage a large amount of important information. This information may include personal records, business documents, financial details, and other confidential data. As organizations depend more on digital platforms, protecting this information from unauthorized access has become an important concern. Although many security methods are available, attackers continue to find different ways to enter systems and access sensitive files. Because of this, cybersecurity systems need to do more than simply block suspicious activities; they should also help identify possible threats at an early stage.

Traditional security methods mainly depend on techniques such as authentication, access control, firewalls, and monitoring tools. These methods are necessary for protecting systems, but they may not always identify unusual activities performed by a user who already has valid access. For example, a person with legitimate account credentials might try to open confidential files that are not normally required for their work. If the activity does not clearly violate an existing security rule, it may be difficult to recognize it as a potential threat. This creates a need for security approaches that consider user behaviour and the circumstances in which files are accessed.

Cyber deception is one approach that can support threat detection by introducing misleading resources into a system. These resources may include decoy files, fake documents, or other digital objects that appear useful to an attacker but do not contain genuine sensitive information. When someone interacts with a carefully placed decoy, the activity can provide an indication of possible unauthorized access. One example is the use of honeyfiles [1], which are designed to attract attention and help security teams identify suspicious behaviour. Unlike ordinary security controls, deception techniques can provide useful signals about the actions of a person who is exploring a system.

However, the effectiveness of a deception-based system depends on how well its decoy resources fit the situation. If the same fake files are placed in every location and remain unchanged for a long time, an experienced attacker may eventually learn to recognize them. Similarly, treating every unusual file-access request as malicious could affect genuine users who have valid reasons for accessing files in an unexpected way. These challenges suggest that deception should be supported by contextual analysis rather than relying only on fixed rules. Information such as access history, device details, time of access, location-related signals, and file sensitivity may help a system make a more informed decision.

The proposed Adaptive Cyber Deception System Using AI combines contextual risk assessment with a flexible deception mechanism. When a file-access request occurs, the system evaluates relevant information and uses the resulting risk assessment to decide on a response. Depending on the decision, it may provide the original file, present a modified version, or generate a suitable decoy document. The decoy is created at the time of the request and carries a traceable identifier, so that suspicious activity can be investigated further.

This paper makes the following contributions. (1) A risk score for every file request, which combines a weighted sum of context factors with an anomaly score from an Isolation Forest trained for each user. (2) A trust value that can lower the risk by a limited amount but never skips the check. (3) A decision engine with three responses and some extra rules for sensitive files. (4) Decoys that are created on demand with unique trace IDs, so no decoy files have to be stored. (5) A hash-chained audit log and an administrator console. The rest of the paper covers related work (Section II), the system (III), the setup (IV), the results (V), the conclusion (VI) and future work (VII).

---

### II. LITERATURE REVIEW

#### A. Cyber Deception for Active Defence
Cyber deception means placing misleading resources in a system so that attackers waste effort on them and defenders get an early warning. Zhang and Thing [2] reviewed thirty years of deception work, covering honeypots, honeytokens and moving target defence. Mohan et al. [3] looked at how computational intelligence is used for defensive deception. Qin et al. [4] surveyed honey-X tools such as honeypots, honeynets and honeytokens, and how they are combined with moving target defence, game theory and machine learning. Javadpour et al. [5] compared techniques that make honeypots harder to detect, and they note that an attacker who spots the deception may change tactics. Most of this work is about hosts and networks. It does not deal with what one user should see when opening one file.

#### B. Honeyfiles and Deceptive Documents
Honeyfiles, introduced by Yuill et al. [1], are bait files kept on a file server. An alarm is sent when someone opens one. They were built as an addition to the file server, and any user could turn one of their own files into a honeyfile. This helps against insiders who already have a valid login. But a honeyfile is fixed. It looks the same to everyone and does not depend on who is asking for it. Taofeek et al. [6] pointed out that earlier ways of making fake documents used symbols, junk text or random text, which do not look real, so they built a neural model that creates believable decoy messages from an input message. Kamdem and Nkenlifack [7] use text generation to produce fake data from the real data of an information system, for use at different levels of deception. In ADCS the decoy is made at the time of a risky request, from the structure and metadata of the file being asked for, and each decoy gets its own trace ID.

#### C. On-Demand and Generated Decoys
Beltrán-López et al. [8] redirect an attacker to a honeypot that is created on demand as a copy of the attacked asset and filled with realistic fake data from a language model. GenPot [9] uses a fine-tuned language model to answer requests like a real service would (command line, API and web) without a vulnerable backend. Yang et al. [10] built a highly interactive honeypot system in which all honeypots are managed from one central node. Zielinski and Kholidy [11] describe how attackers have learned to recognize honeypots, which is why honeypots need to be convincing. All of these work at the level of servers and services. ADCS works on individual file requests.

#### D. Behaviour-Based and Insider-Threat Detection
Insider threats are hard to catch because the insider already has valid credentials. Al-Mhiqani et al. [12] reviewed insider threat detection, including the behaviours studied, the machine learning methods, the datasets and the metrics, and they point out problems such as the lack of real cases. Isolation Forest [13] separates points using random splits and does not need labelled attacks, so we train one for each user on that user’s own history.

#### E. Adaptive Deception and Zero Trust
Ramaraj and Govindasamy [14] combine deception with simulated attacks created by GANs and a reinforcement learning agent. Aly et al. [15] combine real-time threat detection with adaptive deception in Kubernetes. Both protect networks or infrastructure. The zero trust architecture of NIST [16] says that no request should be trusted only because of where it comes from, and that every request should be evaluated. We follow the same idea for files: a user with a good history is checked more lightly, but is still checked.

#### F. Research Gap and Position of This Work
To sum up, honeyfiles and honeypots give a useful signal, but they usually depend on decoys prepared in advance, or they work on the network. Insider-threat methods give risk scores, but they usually end with an alert and do not decide what the user is shown. ADCS puts a per-user risk score, a limited trust value, extra rules for sensitive files, on-demand decoys with trace IDs and a tamper-evident log into one file access workflow. None of these parts is new on its own. What we add is the way they work together, and a working prototype to test it.

---

### III. SYSTEM DESIGN AND METHODOLOGY

#### A. System Overview
ADCS sits between the user and the file storage. The storage can be a local system, a cloud platform or an enterprise file system. Every file request is caught first, and the user gets content only after ADCS has decided what to return. Fig. 1 shows the blocks. A request (102) from the user device (101) reaches the file access interception module (103). The behavioural risk evaluation engine (104) uses the request, the context information (105) and the stored behaviour of the user (106) to produce a risk score (107). The decision engine (108) then chooses the original file (109), a modified file (110) or a decoy (112), which the dynamic content generation module (111) creates. The real files are in the file storage (113). A security log and an administrator console record and show what happened.

#### B. Request Interception
In our prototype, all file requests go through one endpoint, POST /files/access, which the web console calls when a user asks for a protected file. Before anything is returned, the policy engine and the decision engine look at the request and select the response mode. The design assumes that there is no other way to reach the files.

#### C. Context Extraction
For each request we collect the user, the time, the location, the device, how often the user has been accessing files recently, and the sensitivity of the file (Table I). Time is not judged against the server clock. It is converted to the user’s local time zone and compared with the hours that user normally works, so a user in another time zone is not flagged just for that. In the prototype the location comes from the browser together with an accuracy radius, and it is saved only if the user agreed to share it. The console marks it as unverified.

**Table I. Parameters used in risk evaluation**
| Parameter | What is checked |
|---|---|
| Time of access | Hour in the user’s local time zone against the usual hours |
| Location | Consistency with the usual locations of the user |
| Device | Whether the device is familiar for this user |
| Access frequency | Request rate against the normal rate of the user |
| File sensitivity | Sensitivity score of the requested file |
| Anomaly score | Output of the per-user Isolation Forest |

#### D. Behavioural Risk Score
Each item in Table I is turned into a sub-score $s_i$ between 0 and 1, where a higher value means more suspicious. The risk score is the weighted sum
$$R = \sum_{i=1}^{6} w_i s_i \quad (1)$$
with $\sum w_i = 1$, where the weights $w_i$ are configurable. Five of the sub-scores come from checks on the context, and the sixth is the anomaly score of the machine learning component.

The model is an Isolation Forest [13], trained for each user on that user’s earlier access records. It does not need any labelled attack data. The anomaly score in the system is the rank of the request among that user’s baseline scores, so it is not a probability. Two cut-offs are used, 0.95 for suspicious and 0.99 for highly anomalous. Because the model learns what is normal for each user, one access to a sensitive file that the user never opens can still get a high score, even though it is only a single action.

#### E. Trust and Effective Risk
Every user has a trust value $T$ between 0 and 1. After each request it is updated as an exponentially weighted value using the risk score of that request, so it moves slowly. The trust value then reduces the risk of the next request. The effective risk is
$$R_{\text{eff}} = R (1 - 0.3 T) \quad (2)$$
This means that full trust lowers the risk by 30 percent at most. Trust changes how closely a user is watched, but the check itself is never skipped.

#### F. Decision Engine
The decision engine compares $R_{\text{eff}}$ with two thresholds, 0.40 for moderate risk and 0.70 for high risk (Fig. 2). Below 0.40 the original file is returned. From 0.40 up to 0.70 the user gets a modified file with sensitive content masked or removed. At 0.70 and above a decoy is generated. These values are saved as policy and can be changed from the console. The console itself says they are provisional and need calibration on representative held-out data.

**Table II. Conditions that select a decoy**
| Condition | Rule |
|---|---|
| High effective risk | $R_{\text{eff}} \ge 0.70$ |
| Sensitive file, unfamiliar device, anomaly | Sensitivity $\ge 0.80$, device score $\ge 0.80$, anomaly score $\ge 0.95$ |
| Sensitive file, extreme anomaly | Sensitivity $\ge 0.80$ and anomaly score $\ge 0.99$ |
| Repeated access to sensitive files | Sensitivity $\ge 0.80$ and access-frequency band $\ge 0.80$ |
| Moderate-risk random draw | In the moderate band, probability up to 20% |

#### G. On-Demand Decoy Generation
A decoy is created during the request itself, so there is no stored set of decoy files. The content generation module reads the original file only to find its type and structure, for example the columns of a table or the layout of a document, and it does not copy the sensitive content. It then builds a new file of the same format, with the sensitive fields replaced by made-up values.

Each decoy gets a unique trace ID, which is ADCS followed by 32 hexadecimal characters. The ID is also part of the file name, for example `demo_DECOY_ADCS-(ID).txt`. If the decoy is opened or sent outside the system, the ID tells us which request it came from. Canary honeytoken files have shorter IDs that start with CANARY.

#### H. Alerts and Feedback
When a trace ID or a canary honeytoken is triggered, ADCS saves a trace event and raises an alert. There are two alert types, a high-severity deception trace alert and a critical canary honeytoken alert. An administrator moves an alert from OPEN to INVESTIGATING to RESOLVED, and each change is stored with the user and the time. After a response is delivered, the later behaviour of the user, such as repeated tries on related sensitive files, is used as feedback in later risk checks and to update the baseline of that user.

#### I. Hash-Chained Audit Log
Every decision is written to a security log with the actor, action, target, status and details such as the request ID, the response mode and the policy that was applied. The entries are linked in a hash chain, which is similar in idea to the secure logs of Schneier and Kelsey [17]. If $e_i$ is the $i$-th entry and $H$ is a cryptographic hash function, the stored hash is
$$h_i = H(h_{i-1} \parallel e_i) \quad (3)$$
with $h_0$ a fixed starting value. If an earlier entry is changed or deleted, all later hashes change. The console checks the chain together with a keyed checkpoint of the end of the log and shows how many records were checked.

#### J. Administrator Console
The administrator console has pages for users, protected files, access logs, risk monitoring, alerts, deception and trace records, the audit log, analytics, settings and account security. For users, an administrator can see the role, department, device and login location, edit or disable the account, and reset the password or the multi-factor authentication. The security page shows the multi-factor status and a server-managed session that is revoked when the user signs out.

---

### IV. EXPERIMENTAL SETUP

#### A. Prototype Deployment
The prototype was run on a single Windows development machine, with the administrator console served locally. The back end is written in Python with FastAPI and offers a REST API for login, protected file access, risk evaluation, deception decisions, monitoring and administration. The policy engine and the decision engine sit behind the access endpoint described in Section III-B. Data is kept in an SQLite database, which holds the users, sessions, protected file details, access events, trust and behaviour records, traces, alerts, audit events and system settings. The per-user Isolation Forest is built with scikit-learn. The front end is a React and TypeScript application built with Vite, and it talks to the back end through an API client.

#### B. Accounts and Protected Files
The test setup has four accounts and three protected files. Table III lists the accounts, and Table IV lists the files with their owner department and sensitivity score. All three files are in the high sensitivity class.

**Table III. Accounts in the test setup**
| Account | Role | Department | Device |
|---|---|---|---|
| adcs-demo-admin | Admin | Security | admin-console |
| nachiket123 | Admin | Security | Windows |
| testuser | User | Finance | Corporate-Laptop-01 |
| user123 | User | Human Resources | Windows |

**Table IV. Protected files**
| File | Format | Department | Sensitivity |
|---|---|---|---|
| demo.txt | Txt | Finance | 0.85 |
| q3-financial-report.csv | Csv | Finance | 0.70 |
| synthetic-personnel-record.txt | Txt | Human Resources | 0.90 |

#### C. Test Requests
Twenty file access requests were recorded by the system on 21 and 22 October 2026. For each request the system stored the user account, target file, risk level, risk score, and response. The alert list of the console also contains canary honeytoken alerts that are attributed to an account named workstation_insider, on files such as `Confidential_Executive_Payroll_2026.docx` and `Decoy_Credentials_Vault.txt`.

#### D. Evaluation Measures
The results are reported as the number of requests that received each response mode, the number of alerts and traces, and the result of the audit verification. The containment rate is the share of requests that were answered with a modified file or a decoy:
$$\text{Containment rate} = \frac{N_M + N_D}{N} \quad (4)$$
where $N_M$ is the number of modified responses, $N_D$ the number of decoy responses, and $N$ the total number of requests.

---

### V. RESULTS AND ANALYSIS

#### A. Overview of the System
Fig. 3 shows the overview page of the administrator console after the test run. It reports 4 users, 3 protected files, 20 access requests, and 9 open alerts. The chart on the right shows how the 20 decisions were divided between the three response modes.

#### B. Access Decisions
Table V gives the decisions for each day. In total, 9 requests received the original file, 3 received a modified file, and 8 received a decoy. This gives a containment rate of $(3 + 8) / 20 = 55$ percent. The risk levels shown by the console follow the response modes, with low risk for the original file, medium risk for the modified file, and high risk for the decoy.

**Table V. Access decisions by day**
| Date | Original (low) | Modified (medium) | Decoy (high) | Total |
|---|---|---|---|---|
| 21 Oct 2026 | 4 | 2 | 5 | 11 |
| 22 Oct 2026 | 5 | 1 | 3 | 9 |
| Total | 9 | 3 | 8 | 20 |

Fig. 4 shows the most recent entries of the access log. For the file `demo.txt`, the account `nachiket123` first received the original file for requests with scores between 0.36 and 0.42, and the last three requests for the same file received a decoy, also with scores of 0.40 to 0.42. These scores are below the high-risk threshold of 0.70. The audit log records the policy `SENSITIVE_REPEATED_ACCESS` for the decoy responses and `NORMAL_ACCESS` for the earlier original responses. The decoys were therefore chosen by the policy for repeated access to a sensitive file and not by the score alone.

#### C. Decoy Tracing and Alerts
Fig. 5(a) shows the trace record of a decoy that was generated for `demo.txt`. The record contains the trace identifier, the user, the original file, the generated file name that includes the identifier, the detection time, and the investigation status. The console notes that deception is on demand and that no permanent decoy inventory exists. Fig. 5(b) shows a critical canary honeytoken alert for the account `workstation_insider`. Its status moved from OPEN to INVESTIGATING and then to RESOLVED within the same minute, and both changes were recorded with the administrator account.

#### D. Audit Log Verification
Fig. 6 shows the audit log page. The console reported that the audit chain and the keyed tail checkpoint are valid after checking 159 records. The entries show the decision records with the request identifier, event identifier, response mode, and policy. The first entry is the trace detection of the decoy for the request with event 20, which links the trace to the request, a feedback record, and an alert.

#### E. Discussion and Limitations
The results show that the whole path works in the prototype. A request is intercepted, gets a response mode, is written to the hash-chained audit log, and, for decoys, is traced and turned into an alert that an administrator can handle. They do not measure detection accuracy. The test set is small, with 20 requests from a few accounts on three files, and the canary alerts come from one account. The thresholds are provisional according to the console and have not been calibrated on held-out data. The anomaly scores are ranks within the baseline of a user and not probabilities. The login location is reported by the browser and is not verified. We do not report a comparison with a fixed-threshold baseline in this paper. Claims about real organizations need testing with real access data.

---

### VI. CONCLUSION
This paper presented ADCS, a system that protects file access using the behaviour of the user. Each request is intercepted and its risk is estimated from the context, a weighted score and a per-user anomaly score. A trust value with a limited effect changes how closely a user is watched, and extra rules handle sensitive files. Depending on the result, the user gets the original file, a modified file, or a decoy that is created on demand with a unique trace ID. A hash-chained audit log and an administrator console help with monitoring and investigation.

In a test run of 20 requests, 9 got the original file, 3 got a modified file and 8 got a decoy, and the audit chain of 159 records was valid. This shows that the prototype works from start to end on a small test set. The results belong to this setup and to these provisional thresholds, and more testing is needed before saying anything about real deployments.

---

### VII. FUTURE WORK
In future work we will calibrate the thresholds and the anomaly cut-offs on representative held-out data, and test the system with more users, more files and more access patterns. We also plan to compare ADCS with a baseline that uses fixed thresholds, and to study false positives for users in different time zones. The login location can be made verifiable instead of browser-reported. The realism of the decoys should be tested with human testers, and more file types can be supported. Finally, ADCS can be connected to existing security monitoring tools so that trace and canary alerts reach security teams directly.

---

### VIII. REFERENCES
[1] J. Yuill, M. Zappe, D. Denning, and F. Feer, "Honeyfiles: Deceptive files for intrusion detection," in *Proc. 5th Annu. IEEE SMC Inf. Assurance Workshop*, 2004, pp. 116–122, doi: 10.1109/IAW.2004.1437806.  
[2] L. Zhang and V. L. L. Thing, "Three decades of deception techniques in active cyber defense: Retrospect and outlook," *Comput. Secur.*, vol. 106, Art. no. 102288, 2021, doi: 10.1016/j.cose.2021.102288.  
[3] P. V. Mohan, S. Dixit, A. Gyaneshwar, U. Chadha, K. Srinivasan, and J. T. Seo, "Leveraging computational intelligence techniques for defensive deception: A review, recent advances, open problems and future directions," *Sensors*, vol. 22, no. 6, Art. no. 2194, 2022, doi: 10.3390/s22062194.  
[4] X. Qin, F. Jiang, M. Cen, and R. Doss, "Hybrid cyber defense strategies using Honey-X: A survey," *Comput. Netw.*, vol. 230, Art. no. 109776, Jul. 2023, doi: 10.1016/j.comnet.2023.109776.  
[5] A. Javadpour, F. Ja'fari, T. Taleb, M. Shojafar, and C. Benzaïd, "A comprehensive survey on cyber deception techniques to improve honeypot performance," *Comput. Secur.*, vol. 140, Art. no. 103792, 2024, doi: 10.1016/j.cose.2024.103792.  
[6] O. T. Taofeek, M. Alawida, A. Alabdulatif, A. E. Omolara, and O. I. Abiodun, "A cognitive deception model for generating fake documents to curb data exfiltration in networks during cyber-attacks," *IEEE Access*, vol. 10, 2022, doi: 10.1109/ACCESS.2022.3166628.  
[7] I. G. K. Kamdem and M. Nkenlifack, "Cyber deception using NLP," *J. Inf. Secur.*, vol. 15, no. 2, pp. 279–297, Apr. 2024, doi: 10.4236/jis.2024.152016.  
[8] P. Beltrán-López et al., "Reactive cyber deception: Stealth-based adaptive redirection to on-demand honeypots with AI-driven data generation," *Comput. Netw.*, vol. 281, Art. no. 112203, 2026, doi: 10.1016/j.comnet.2026.112203.  
[9] A. Lara-Gutierrez, J. Zamorano, and J. A. Onieva, "GenPot: A generative honeypot architecture for adaptive web and API interaction," *Appl. Intell.*, vol. 56, Art. no. 419, 2026, doi: 10.1007/s10489-026-07442-4.  
[10] X. Yang, J. Yuan, H. Yang, Y. Kong, H. Zhang, and J. Zhao, "A highly interactive honeypot-based approach to network threat management," *Future Internet*, vol. 15, no. 4, Art. no. 127, 2023, doi: 10.3390/fi15040127.  
[11] D. Zielinski and H. A. Kholidy, "An analysis of honeypots and their impact as a cyber deception tactic," *arXiv preprint arXiv:2301.00045*, 2023.  
[12] M. N. Al-Mhiqani et al., "A review of insider threat detection: Classification, machine learning techniques, datasets, open challenges, and recommendations," *Appl. Sci.*, vol. 10, no. 15, Art. no. 5208, 2020, doi: 10.3390/app10155208.  
[13] F. T. Liu, K. M. Ting, and Z.-H. Zhou, "Isolation forest," in *Proc. 8th IEEE Int. Conf. Data Mining (ICDM)*, Pisa, Italy, 2008, pp. 413–422, doi: 10.1109/ICDM.2008.17.  
[14] R. Ramaraj and U. Govindasamy, "Self-adaptive cyber deception and resilient network defense via adversarial environment simulation," *Sci. Rep.*, 2026, doi: 10.1038/s41598-026-59245-9.  
[15] A. Aly, A. M. Hamad, M. Al-Qutt, and M. Fayez, "Real-time multi-class threat detection and adaptive deception in Kubernetes environments," *Sci. Rep.*, vol. 15, Art. no. 8924, 2025, doi: 10.1038/s41598-025-91606-8.  
[16] S. Rose, O. Borchert, S. Mitchell, and S. Connelly, "Zero trust architecture," National Institute of Standards and Technology, Gaithersburg, MD, USA, NIST Special Publication 800-207, Aug. 2020, doi: 10.6028/NIST.SP.800-207.  
[17] B. Schneier and J. Kelsey, "Cryptographic support for secure logs on untrusted machines," in *Proc. 7th USENIX Security Symp.*, Jan. 1998, pp. 53–62.

