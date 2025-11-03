graph [
  directed 0
  node [ id 0 label "0" set "A" price 0.0 ]
  node [ id 1 label "1" set "A" price 0.0 ]
  node [ id 2 label "2" set "B" ]
  node [ id 3 label "3" set "B" ]

  # Both buyers prefer seller 0 at first, so price on 0 will rise
  edge [ source 2 target 0 valuation 10 ]
  edge [ source 2 target 1 valuation 9 ]
  edge [ source 3 target 0 valuation 10 ]
  edge [ source 3 target 1 valuation 8 ]
]
