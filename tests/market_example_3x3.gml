graph [
  directed 0
  # Sellers A = {0,1,2}
  node [ id 0 label "0" set "A" price 1.0 ]
  node [ id 1 label "1" set "A" price 0.0 ]
  node [ id 2 label "2" set "A" price 0.5 ]

  # Buyers  B = {3,4,5}
  node [ id 3 label "3" set "B" ]
  node [ id 4 label "4" set "B" ]
  node [ id 5 label "5" set "B" ]

  # Valuations (some ties to exercise preferred-seller edges)
  edge [ source 3 target 0 valuation 8 ]
  edge [ source 3 target 1 valuation 8 ]
  edge [ source 3 target 2 valuation 6 ]

  edge [ source 4 target 0 valuation 7 ]
  edge [ source 4 target 1 valuation 9 ]
  edge [ source 4 target 2 valuation 7 ]

  edge [ source 5 target 0 valuation 6 ]
  edge [ source 5 target 1 valuation 6 ]
  edge [ source 5 target 2 valuation 9 ]
]
